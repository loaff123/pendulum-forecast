"""Audit the browser bundle from the original CSVs using only the standard library.

Run `python tests/test_artifact.py` to print the numerical comparison. The
frozen coefficients are inputs. Integration and scoring are independent of
the production solver, the exported sensor arrays and the browser code.
"""

import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORECAST = slice(2000, 6000)  # [20, 60) s at 100 Hz


def integrate(theta, omega, k, b, c):
    """Classical RK4, ten 1 ms steps per sample. Return degrees at sensor times."""
    def acceleration(x, v):
        return -k * math.sin(x) - (b + c * abs(v)) * v

    out = [math.degrees(theta)]
    h = 0.001
    for _ in range(5999):
        for _ in range(10):
            a1 = acceleration(theta, omega)
            v2 = omega + h * a1 / 2
            a2 = acceleration(theta + h * omega / 2, v2)
            v3 = omega + h * a2 / 2
            a3 = acceleration(theta + h * v2 / 2, v3)
            v4 = omega + h * a3
            a4 = acceleration(theta + h * v3, v4)
            theta += h * (omega + 2 * v2 + 2 * v3 + v4) / 6
            omega += h * (a1 + 2 * a2 + 2 * a3 + a4) / 6
        out.append(math.degrees(theta))
    return out


def errors(first, second):
    return [abs(a - b) for a, b in zip(first, second, strict=True)]


def mae(absolute_errors, window=FORECAST):
    values = absolute_errors[window]
    return math.fsum(values) / len(values)


def sensitivity(trial, start, k, b, measured, reference):
    """Does agreement early in a run guarantee accuracy later? Change only k."""
    perturbed = integrate(*start, k * 1.01, b, 0)
    first_second = slice(1, 100)  # exclude the initialization sample
    baseline = errors(reference, measured)
    counterexample = errors(perturbed, measured)
    for label, window in [("0 < t < 1", first_second), ("20 ≤ t < 60", FORECAST)]:
        print(f"Trial {trial} linear, {label} s, MAE with k and 1.01k respectively "
              f"{mae(baseline, window):.6f}° and {mae(counterexample, window):.6f}°")
    assert abs(mae(baseline, first_second) - mae(counterexample, first_second)) < 0.5
    return mae(counterexample) - mae(baseline)


def check_metrics(metrics, trial, law, absolute_errors):
    windows = {"forecast": FORECAST}
    if trial != 1:
        windows["independent"] = slice(1, 6000)
    for name, window in windows.items():
        row = metrics.pop((trial, law, name))
        values = absolute_errors[window]
        rms = math.sqrt(math.fsum(x * x for x in values) / len(values))
        assert int(row["count"]) == len(values)
        assert abs(float(row["mae_deg"]) - mae(absolute_errors, window)) < 1e-5
        assert abs(float(row["rmse_deg"]) - rms) < 1e-5


def inspect_bad_interval(rows, measured, predicted):
    """Reproduce the linear-drag failure on the second run."""
    deviations = errors(measured, predicted)
    start = max(range(2000, 6000, 500), key=lambda i: mae(deviations, slice(i, i + 500)))
    assert start == 4000  # worst non-overlapping 5 s block in the forecast
    worst = max(range(start, start + 500), key=deviations.__getitem__)
    observed_peak = max(i for i in range(worst) if rows[i]["is_peak"] == "1")
    model_peak = max(range(observed_peak - 40, observed_peak + 41), key=predicted.__getitem__)
    print(f"Trial 2 linear, 40 ≤ t < 45 s, MAE {mae(deviations, slice(4000, 4500)):.6f}°")
    print(f"At {worst/100:.2f} s, measured {measured[worst]:.4f}°, "
          f"predicted {predicted[worst]:.4f}°, difference {deviations[worst]:.4f}°")
    print(f"Measured peak {measured[observed_peak]:.4f}° at {observed_peak/100:.2f} s, "
          f"predicted {predicted[model_peak]:.4f}° at {model_peak/100:.2f} s")


def test_browser_bundle():
    bundle = json.loads((ROOT / "web/trajectories.json").read_text(encoding="utf-8"))
    with (ROOT / "results/metrics.csv").open(encoding="utf-8", newline="") as f:
        scores = list(csv.DictReader(f))
    metrics = {(int(r["trial"]), r["law"], r["window"]): r for r in scores}
    assert len(metrics) == len(scores) == 15
    p = bundle["params"]
    assert len(bundle["trials"]) == 3
    assert bundle["time"] == [i / 100 for i in range(6000)]
    laws = {"none": (0, 0), "linear": (p["b"], 0), "quadratic": (0, p["c"])}
    changes = []
    for trial, series in enumerate(bundle["trials"], start=1):
        source = ROOT / f"data/cleaned_data/len1_cond2_{trial}.csv"
        with source.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        assert [float(r["time"]) for r in rows] == bundle["time"]
        measured = [math.degrees(float(r["angle"])) for r in rows]
        assert max(errors(measured, series["measured"])) < 1e-8
        start = (float(rows[0]["angle"]), float(rows[0]["angular_velocity"]))
        for law, (b, c) in laws.items():
            predicted = integrate(*start, p["k"], b, c)
            deviation = max(errors(predicted, series[law]))
            absolute_errors = errors(predicted, measured)
            check_metrics(metrics, trial, law, absolute_errors)
            independent = mae(absolute_errors)
            cached = mae(errors(series[law], series["measured"]))
            print(f"Trial {trial} {law:9s}   forecast MAE {independent:.6f}°   "
                  f"bundle {cached:.6f}°   max trajectory difference {deviation:.2g}°")
            assert deviation < 0.0001
            assert f"{independent:.2f}" == f"{cached:.2f}"
            if law == "linear":
                changes.append(sensitivity(trial, start, p["k"], b, measured, predicted))
                if trial == 1:
                    assert round(independent, 2) == 3.29
                if trial == 2:
                    inspect_bad_interval(rows, measured, predicted)
    assert not metrics
    # A perturbation that hurts trial 1 improves both repeats in this dataset.
    assert changes[0] > 0 and max(changes[1:]) < 0


if __name__ == "__main__":
    test_browser_bundle()
