"""Exercise the input checks on the recorded trials and deliberately damaged copies."""

import json

import numpy as np
import pytest

from pendulum.data import audit, load_data


def test_three_real_trials():
    length, trials = load_data()
    assert length == 0.236 and len(trials) == 3
    for trial, n in zip(trials, [118, 117, 118], strict=True):
        report = audit(trial)
        json.dumps(report, allow_nan=False)
        assert report["rows"] == 6000
        assert report["peak_count"] == n
        assert report["velocity_correlation"] > 0.999
        assert report["velocity_rmse_rad_s"] < 0.055
        assert not report["angle_offset_flag"]


@pytest.fixture
def trial():
    return load_data()[1][0]


def test_missing_duplicate_or_shifted_time(trial):
    with pytest.raises(ValueError, match="missing"):
        audit(np.delete(trial, 2345, axis=0))
    with pytest.raises(ValueError, match="duplicate"):
        audit(np.insert(trial, 90, trial[90], axis=0))
    trial[:, 0] += 0.01
    with pytest.raises(ValueError, match="time grid"):
        audit(trial)


def test_quality_checks_cannot_silently_modify_the_input(trial):
    trial[:, 1] += 0.02
    trial.flags.writeable = False
    report = audit(trial)
    assert report["angle_offset_flag"]
    assert report["angle_offset_rad"] == pytest.approx(0.0215)


@pytest.mark.parametrize("scale", [-1, 180 / np.pi, 0])
def test_wrong_velocity_sign_scale_or_stuck_sensor(trial, scale):
    trial[:, 2] *= scale
    with pytest.raises(ValueError, match="velocity"):
        audit(trial)


@pytest.mark.parametrize("column,value", [(1, np.nan), (2, np.inf), (3, -1), (3, 1)])
def test_nonfinite_data_and_bogus_peaks(trial, column, value):
    trial[1, column] = value
    with pytest.raises(ValueError):
        audit(trial)


def test_truncated_peak_flags(trial):
    trial[4000:, 3] = 0
    with pytest.raises(ValueError, match="is_peak"):
        audit(trial)
