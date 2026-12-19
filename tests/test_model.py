"""Physics, noiseless identification and information-boundary tests."""

import json
from pathlib import Path

import numpy as np
import pytest

from pendulum.data import load_data
from pendulum.model import G, LAWS, TIGHT, Parameters, energy, fit, predict, rhs, simulate


def test_units_signs_and_nonnegative_drag():
    # Restoring acceleration at ±π/2 equals ∓k. Drag must oppose both directions.
    for sign in (-1, 1):
        assert rhs(0, [sign * np.pi / 2, 0], 40, 0, 0) == (0, -40 * sign)
        assert rhs(0, [0, sign * 2], 40, 0.5, 0) == (sign * 2, -sign)
        assert rhs(0, [0, sign * 2], 40, 0, 0.5) == (sign * 2, -2 * sign)
    with pytest.raises(ValueError):
        Parameters(40, -0.1, 0)
    with pytest.raises(ValueError):
        Parameters(40, 0, -0.1)


def test_small_angle_period_in_seconds():
    k = G / 0.236
    times = np.linspace(0, 2 * np.pi / np.sqrt(k), 5)
    theta, omega = simulate(times, [1e-4, 0], Parameters(k, 0, 0), "none")
    np.testing.assert_allclose(theta / 1e-4, [1, 0, -1, 0, 1], atol=1e-7)
    assert omega[1] == pytest.approx(-np.sqrt(k) * 1e-4, abs=1e-10)


@pytest.mark.parametrize("law", ["linear", "quadratic"])
def test_noiseless_parameter_recovery(law):
    # Generate under a known single law and refit that law, away from the seed.
    truth = Parameters(39.8, 0.035, 0.017)
    time = np.arange(500) / 100
    state = simulate(time, [0.45, -1.6], truth, law, TIGHT)
    trial = np.column_stack([time, *state, np.zeros_like(time)])
    result = fit(trial, 0.236, laws=(law,))
    assert result.k == pytest.approx(truth.k, rel=1e-6)
    if law == "linear":
        assert result.b == pytest.approx(truth.b, rel=1e-5)
    else:
        assert result.c == pytest.approx(truth.c, rel=1e-5)


@pytest.fixture(scope="module")
def experiment():
    length, trials = load_data()
    params = fit(trials[0], length)
    return length, trials, params, [predict(trial, params) for trial in trials]


def test_cached_coefficients_match_training(experiment):
    length, _, params, _ = experiment
    path = Path(__file__).resolve().parents[1] / "web/trajectories.json"
    cached = json.loads(path.read_text(encoding="utf-8"))["params"]
    assert cached["length"] == length
    assert cached["g"] == G
    np.testing.assert_allclose(
        [cached["k"], cached["b"], cached["c"]], [params.k, params.b, params.c], rtol=1e-5
    )


def test_no_future_observation_leakage(experiment):
    length, trials, params, original = experiment
    # Keep time, but destroy *all* observations at the boundary and thereafter.
    # For the independent trials, destroy every observation after initialization.
    changed = [trial.copy() for trial in trials]
    changed[0][2000:, 1:] = np.nan
    for trial in changed[1:]:
        trial[1:, 1:] = np.nan
    refit = fit(changed[0], length)
    assert params == refit
    for trial, models in zip(changed, original, strict=True):
        rerun = predict(trial, refit)
        for law in LAWS:
            np.testing.assert_array_equal(models[law][:, 0], trial[0, 1:3])
            np.testing.assert_array_equal(rerun[law], models[law])


def test_energy_conservation_and_dissipation(experiment):
    _, _, params, runs = experiment
    for models in runs:
        for law, state in models.items():
            e = energy(state, params.k)
            fraction = e / e[0]
            if law == "none":
                np.testing.assert_allclose(fraction, 1, rtol=1e-7)
            else:
                assert np.max(np.diff(fraction)) <= 1e-7
                assert fraction[-1] < 1
