"""Dynamics, joint training and open-loop forecasts. All internal angles use radians."""

from dataclasses import dataclass
from functools import lru_cache
from math import sin

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import least_squares

G = 9.799  # m/s², approximate local value given by the data authors
CUTOFF = 20.0
LAWS = ("none", "linear", "quadratic")
NORMAL = (1e-11, 1e-13)  # rtol, atol
TIGHT = (1e-13, 1e-15)


@dataclass(frozen=True)
class Parameters:
    k: float  # s⁻²
    b: float  # s⁻¹
    c: float  # rad⁻¹, treating radians explicitly in angular velocity

    def __post_init__(self):
        if not (self.k > 0 and self.b >= 0 and self.c >= 0):
            raise ValueError("Require k > 0 and nonnegative drag coefficients")


def rhs(_t, state, k, b, c):
    theta, omega = state
    return omega, -k * sin(theta) - (b + c * abs(omega)) * omega


def simulate(time, initial, params, law, tol=NORMAL):
    """Single uninterrupted solution, including the initial sample."""
    if law not in LAWS:
        raise ValueError(f"Unknown drag law {law}")
    sol = solve_ivp(
        rhs, (time[0], time[-1]), initial,
        args=(params.k, params.b if law == "linear" else 0.0,
              params.c if law == "quadratic" else 0.0),
        t_eval=time, method="DOP853", rtol=tol[0], atol=tol[1],
    )
    if not sol.success:
        raise RuntimeError(sol.message)
    return sol.y


def fit(first, length, tol=NORMAL, laws=("linear", "quadratic")):
    """Share one k across both damped models. Single-law mode is for recovery tests."""
    train = first[(first[:, 0] >= 0) & (first[:, 0] < CUTOFF)]
    time, angle = train[:, 0], train[:, 1]
    initial = train[0, 1:3]
    nominal = G / length

    def unpack(x):
        coeffs = dict(zip(laws, x[1:], strict=True))
        return Parameters(float(x[0]), float(coeffs.get("linear", 0)),
                          float(coeffs.get("quadratic", 0)))

    # Reuse the other law's solution when finite differences vary only b or c.
    @lru_cache(maxsize=8)
    def residual(law, k, coefficient):
        if law == "linear":
            params = Parameters(k, coefficient, 0.0)
        else:
            params = Parameters(k, 0.0, coefficient)
        return simulate(time, initial, params, law, tol)[0] - angle

    def objective(x):
        return np.concatenate([
            residual(law, float(x[0]), float(coefficient))
            for law, coefficient in zip(laws, x[1:], strict=True)
        ])

    initial_drag = {"linear": 0.05, "quadratic": 0.02}
    fit_result = least_squares(
        objective, [nominal, *(initial_drag[law] for law in laws)],
        bounds=([0.8 * nominal] + [0.] * len(laws), [1.2 * nominal] + [1.] * len(laws)),
        jac="3-point", diff_step=[1e-5] + [1e-3] * len(laws), x_scale="jac",
    )
    if not fit_result.success:
        raise RuntimeError(fit_result.message)
    return unpack(fit_result.x)


def predict(trial, params, tol=NORMAL):
    """After initialization, only the timestamp column is used."""
    return {law: simulate(trial[:, 0], trial[0, 1:3], params, law, tol) for law in LAWS}


def energy(state, k):
    """Mechanical energy per unit moment of inertia, s⁻²."""
    theta, omega = state
    return 0.5 * omega**2 + k * (1 - np.cos(theta))
