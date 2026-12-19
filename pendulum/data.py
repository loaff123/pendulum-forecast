"""Load the three cleaned len1/cond2 sensor records and audit them without adjustment."""

import json
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parents[1] / "data"
HEADER = "time,angle,angular_velocity,is_peak"
HZ = 100
GRID = np.arange(60 * HZ) / HZ


def load_data() -> tuple[float, list[np.ndarray]]:
    """Read length in metres and columns in s, rad, rad/s and a binary peak flag."""
    lengths = json.loads((DATA / "pendulum_length.json").read_text(encoding="utf-8"))
    length = lengths["dictData"]["len1"]
    if not (0 < length < np.inf and length == lengths["listData"][0]):
        raise ValueError("Invalid or inconsistent len1 length")
    trials = []
    for i in range(1, 4):
        path = DATA / "cleaned_data" / f"len1_cond2_{i}.csv"
        with path.open(encoding="utf-8") as stream:
            if stream.readline().strip() != HEADER:
                raise ValueError(f"{path.name} must contain {HEADER} in that order")
            trials.append(np.loadtxt(stream, delimiter=",", ndmin=2))
    return length, trials


def audit(trial: np.ndarray) -> dict:
    """Full-record diagnostics only. Never feed these estimates back into the fit."""
    if trial.ndim != 2 or trial.shape[1] != 4 or not np.isfinite(trial).all():
        raise ValueError("Expected four finite columns")
    time, theta, omega, is_peak = trial.T
    if np.unique(time).size != time.size:
        raise ValueError("Found duplicate timestamps")
    if time.size != GRID.size:
        raise ValueError(f"Expected 6000 rows, got {time.size} (missing or extra rows)")
    if not np.allclose(time, GRID, rtol=0, atol=1e-9):
        raise ValueError("Expected time grid from 0.00 to 59.99 s at 100 Hz")
    if np.max(np.abs(theta)) >= np.pi:
        raise ValueError("Expected swinging angles within ±π radians")

    if not np.isin(is_peak, [0, 1]).all():
        raise ValueError("is_peak must be binary")
    indices = np.flatnonzero(is_peak)
    peaks = theta[indices]
    # For these records each half swing takes about 0.5 s. Accept plateaus.
    if len(peaks) < 2 or time[indices[0]] > 1 or time[indices[-1]] < 59:
        raise ValueError("Expected is_peak marks throughout the record")
    if np.any(peaks[:-1] * peaks[1:] >= 0) or np.any(np.abs(np.diff(time[indices]) - 0.5) > 0.15):
        raise ValueError("Expected alternating is_peak marks about half a second apart")
    for i in indices:
        if abs(theta[i]) < np.max(np.abs(theta[max(i - 5, 0) : i + 6])):
            raise ValueError(f"Invalid is_peak mark at {time[i]:.2f} s, no local extremum")
    offset = np.median((peaks[1:] + peaks[:-1]) / 2)

    # Use the centred difference at interior timestamps only. Correlation catches
    # a reversed sign, while absolute error also catches a unit scaling mistake.
    derivative = (theta[2:] - theta[:-2]) / (time[2:] - time[:-2])
    measured = omega[1:-1]
    if measured.std() == 0 or derivative.std() == 0:
        raise ValueError("Constant angular velocity or derivative")
    correlation = np.corrcoef(derivative, measured)[0, 1]
    rmse = np.sqrt(np.mean((derivative - measured) ** 2))
    if correlation < 0.99 or rmse > 0.15:
        raise ValueError("Angular velocity disagrees with dθ/dt. Check signs and units")
    return {
        "rows": int(time.size),
        "missing_rows": 0,
        "duplicate_times": 0,
        "sample_rate_hz": HZ,
        "first_time_s": float(time[0]),
        "last_time_s": float(time[-1]),
        "peak_count": int(indices.size),
        "angle_offset_rad": float(offset),
        "angle_offset_deg": float(np.degrees(offset)),
        "angle_offset_flag": bool(abs(offset) > 0.005),
        "velocity_correlation": float(correlation),
        "velocity_rmse_rad_s": float(rmse),
        "velocity_bias_rad_s": float(np.mean(measured - derivative)),
    }
