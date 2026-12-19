"""Recompute the cached demo and scored forecast tables with python -m pendulum."""

import csv
from dataclasses import asdict
import json
from pathlib import Path

import numpy as np

from .data import audit, load_data
from .model import CUTOFF, G, NORMAL, TIGHT, energy, fit, predict

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
WEB = ROOT / "web"


def scores(error):
    return np.mean(np.abs(error)), np.sqrt(np.mean(error**2))


def export(trials, params, length, predictions):
    """Keep precision for analysis. Round only the display arrays to 10⁻⁹ degrees."""
    bundle = {
        "time": trials[0][:, 0].tolist(),
        "params": {"g": G, "length": length, **asdict(params)},
        "trials": [],
    }
    with (
        (RESULTS / "metrics.csv").open("w", newline="", encoding="utf-8") as summary,
        (RESULTS / "trajectories.csv").open("w", newline="", encoding="utf-8") as series,
    ):
        metrics = csv.writer(summary, lineterminator="\n")
        metrics.writerow(["trial", "law", "window", "count", "mae_deg", "rmse_deg"])
        rows = csv.writer(series, lineterminator="\n")
        rows.writerow(["trial", "law", "time_s", "measured_deg", "predicted_deg", "error_deg"])
        for number, (trial, models) in enumerate(zip(trials, predictions, strict=True), 1):
            t, observed = trial[:, 0], np.degrees(trial[:, 1])
            display = {"measured": observed.round(9).tolist()}
            windows = {"forecast": t >= CUTOFF}
            if number > 1:
                windows["independent"] = t > 0
            for law, state in models.items():
                angle = np.degrees(state[0])
                display[law] = angle.round(9).tolist()
                error = angle - observed
                rows.writerows((number, law, *row) for row in zip(t, observed, angle, error, strict=True))
                for window, mask in windows.items():
                    metrics.writerow([number, law, window, mask.sum(), *scores(error[mask])])
            bundle["trials"].append(display)
    (WEB / "trajectories.json").write_text(
        json.dumps(bundle, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8"
    )


def check_physics(trial, models, params, refit):
    """Compare both reintegration and a complete refit under tighter tolerances."""
    reintegrated = predict(trial, params, TIGHT)
    refitted = predict(trial, refit, TIGHT)
    forecast = trial[:, 0] >= CUTOFF
    comparisons = {}
    for law, state in models.items():
        e = energy(state, params.k)
        fraction = e / e[0]
        drift = np.max(np.abs(fraction - 1))
        if law == "none" and drift > 1e-6:
            raise ArithmeticError("Excessive unforced energy drift")
        if law != "none" and (fraction[-1] >= 1 or np.max(np.diff(fraction)) > 1e-6):
            raise ArithmeticError(f"Non-dissipative {law} run")
        delta = np.max(np.abs(np.degrees(state[0] - reintegrated[law][0])))
        delta_refit = np.max(np.abs(np.degrees(state[0] - refitted[law][0])))
        if delta > 0.001 or delta_refit > 0.01:
            raise ArithmeticError(f"Solver tolerance check failed for {law}")
        comparisons[law] = {
            "final_energy_fraction": fraction[-1],
            "max_relative_energy_drift": drift,
            "max_step_energy_change_over_initial": np.max(np.diff(fraction)),
            "max_abs_angle_change_deg_tighter": delta,
            "max_abs_angle_change_deg_tighter_refit": delta_refit,
            "forecast_mae_deg_tighter_refit": scores(
                np.degrees(refitted[law][0, forecast] - trial[forecast, 1])
            )[0],
        }
    return comparisons


def main():
    RESULTS.mkdir(exist_ok=True)
    WEB.mkdir(exist_ok=True)
    length, trials = load_data()
    quality = [audit(trial) for trial in trials]
    params = fit(trials[0], length)
    predictions = [predict(trial, params) for trial in trials]
    print("Fitted", params, flush=True)
    refit = fit(trials[0], length, TIGHT)
    print("Tighter refit", refit, flush=True)
    checks = {
        "nominal_k_per_s2": G / length,
        "effective_length_m_assuming_local_g": G / params.k,
        "parameters": asdict(params),
        "tighter_parameters": asdict(refit),
        "solver": "DOP853",
        "rtol_atol": NORMAL,
        "tighter_rtol_atol": TIGHT,
        "input_audits": quality,
        "physics_by_trial": [
            check_physics(trial, models, params, refit)
            for trial, models in zip(trials, predictions, strict=True)
        ],
    }
    export(trials, params, length, predictions)
    (RESULTS / "diagnostics.json").write_text(
        json.dumps(checks, allow_nan=False, indent=2) + "\n", encoding="utf-8"
    )
    print((RESULTS / "metrics.csv").read_text(encoding="utf-8"), end="")


if __name__ == "__main__":
    main()
