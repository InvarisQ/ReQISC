"""Optimal-time SU(4) gate-scheme planning.

Given a canonical coupling Hamiltonian ``H[a, b, c] = a XX + b YY + c ZZ``
with ``a >= b >= abs(c)`` and a target Weyl coordinate, the solver selects
one of three execution modes:

- ``ND``: no detuning;
- ``EA+``: equal-magnitude, opposite-sign local drives;
- ``EA-``: equal-magnitude, same-sign local drives.

The duration is the smaller of the direct and locally equivalent mirrored
coordinate lower bounds.  Drive parameters are then obtained from the
closed-form no-detuning equations or by numerical solution of the
equal-amplitude transcendental equation.  Among valid numerical roots, the
plan with the smallest ``abs(Omega_1) + abs(Omega_2) + abs(delta)`` penalty
is selected.

Plans are expressed in the canonical coupling frame.  Transforming a device
Hamiltonian into that frame and recovering the surrounding one-qubit
corrections require the device-specific local rotations; those corrections
are not fabricated here.
"""

from __future__ import annotations

import cmath
import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from invaris_reqisc.gates.canonical import canonicalize_coordinate
from invaris_reqisc.gates.matrix import (
    IDENTITY_2,
    PAULI_X,
    PAULI_Y,
    PAULI_Z,
    Matrix,
    add,
    kronecker,
    matrix_exponential,
    scale,
)
from invaris_reqisc.gates.weyl import WeylCoordinate
from invaris_reqisc.hardware.hamiltonian import CouplingHamiltonian

Subscheme = Literal["ND", "EA+", "EA-"]
_SUBSCHEMES: tuple[Subscheme, Subscheme, Subscheme] = ("ND", "EA+", "EA-")


@dataclass(frozen=True)
class GateSchemePlan:
    """Control parameters for one optimal-time canonical gate."""

    target_coordinate: WeylCoordinate
    execution_coordinate: WeylCoordinate
    coupling_coefficients: tuple[float, float, float]
    duration: float
    subscheme: Subscheme
    omega_1: float
    omega_2: float
    delta: float
    used_equivalent_coordinate: bool
    solver_residual: float = 0.0
    alpha: float | None = None
    beta: float | None = None

    @property
    def drive_amplitudes(self) -> tuple[float, float]:
        """Return physical drive amplitudes ``(A_1, A_2)``.

        The solver variables obey ``Omega_1 = -(A_1 + A_2) / 4`` and
        ``Omega_2 = -(A_1 - A_2) / 4``.
        """

        return (
            -2.0 * (self.omega_1 + self.omega_2),
            -2.0 * (self.omega_1 - self.omega_2),
        )

    @property
    def control_penalty(self) -> float:
        """Return the amplitude-plus-detuning selection penalty."""

        return abs(self.omega_1) + abs(self.omega_2) + abs(self.delta)

    def as_dict(self) -> dict[str, object]:
        """Return a JSON-serializable plan record."""

        return {
            "target_coordinate": self.target_coordinate.as_tuple(),
            "execution_coordinate": self.execution_coordinate.as_tuple(),
            "coupling_coefficients": self.coupling_coefficients,
            "duration": self.duration,
            "subscheme": self.subscheme,
            "omega_1": self.omega_1,
            "omega_2": self.omega_2,
            "delta": self.delta,
            "drive_amplitudes": self.drive_amplitudes,
            "used_equivalent_coordinate": self.used_equivalent_coordinate,
            "solver_residual": self.solver_residual,
            "alpha": self.alpha,
            "beta": self.beta,
        }


def _duration_candidates(
    coord: WeylCoordinate, coefficients: tuple[float, float, float]
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    x, y, z = coord.as_tuple()
    a, b, c = coefficients
    if a <= 0:
        raise ValueError("coupling Hamiltonian must have a nonzero canonical coefficient")
    direct = (
        x / a,
        (x + y - z) / (a + b - c),
        (x + y + z) / (a + b + c),
    )
    equivalent = (
        (math.pi / 2.0 - x) / a,
        (math.pi / 2.0 - x + y + z) / (a + b - c),
        (math.pi / 2.0 - x + y - z) / (a + b + c),
    )
    return direct, equivalent


def optimal_duration(coord: WeylCoordinate, coupling: CouplingHamiltonian) -> float:
    """Return the optimal-time lower bound for a canonical gate.

    The result is in inverse units of the coupling coefficients.  For
    example, with XY coupling ``(g/2)(XX + YY)``, a CNOT-class gate has
    duration ``pi / (2g)``.
    """

    canonical = canonicalize_coordinate(coord)
    direct, equivalent = _duration_candidates(canonical, coupling.canonical_coefficients())
    return min(max(direct), max(equivalent))


def _sinc(value: float) -> float:
    return 1.0 if value == 0.0 else math.sin(value) / value


def _smallest_sinc_root(ratio: float, *, minimum_result: float, duration: float) -> float:
    """Return the smallest ``S >= minimum_result`` with sinc(S*duration)=ratio."""

    clamped = max(-1.0, min(1.0, ratio))
    if abs(clamped - 1.0) < 1e-14 and minimum_result <= 0:
        return 0.0
    step = 0.002
    previous_u = 0.0
    previous_value = _sinc(previous_u) - clamped
    # Roots beyond this range imply drives far outside any plausible
    # calibration window; failing loudly is preferable to returning one.
    for index in range(1, 40001):
        u = index * step
        value = _sinc(u) - clamped
        if previous_value == 0.0 or value == 0.0 or previous_value * value < 0:
            low, high = previous_u, u
            low_value = previous_value
            for _ in range(90):
                middle = (low + high) / 2.0
                middle_value = _sinc(middle) - clamped
                if low_value * middle_value <= 0:
                    high = middle
                else:
                    low = middle
                    low_value = middle_value
            root = (low + high) / 2.0
            result = root / duration
            if result + 1e-12 >= minimum_result:
                return result
        previous_u = u
        previous_value = value
    raise ArithmeticError("could not solve the no-detuning sinc equation")


def _solve_no_detuning(
    coord: WeylCoordinate,
    coefficients: tuple[float, float, float],
    duration: float,
) -> tuple[float, float, float]:
    _, y, z = coord.as_tuple()
    _, b, c = coefficients
    if duration == 0.0:
        return (0.0, 0.0, 0.0)

    def solve_one(difference: float, coupling_term: float) -> float:
        if abs(coupling_term) < 1e-15:
            if abs(math.sin(difference)) > 1e-12:
                raise ArithmeticError("no-detuning equation is singular for this coupling")
            return 0.0
        ratio = math.sin(difference) / (coupling_term * duration)
        return _smallest_sinc_root(
            ratio,
            minimum_result=abs(coupling_term),
            duration=duration,
        )

    s_1 = solve_one(y - z, b - c)
    s_2 = solve_one(y + z, b + c)
    omega_1 = 0.5 * math.sqrt(max(0.0, s_1**2 - (b - c) ** 2))
    omega_2 = 0.5 * math.sqrt(max(0.0, s_2**2 - (b + c) ** 2))
    return (omega_1, omega_2, 0.0)


def _equal_amplitude_lhs(alpha: float, beta: float, eta: float, t: float) -> complex:
    denominators = (
        (1.0 - alpha + beta) * (1.0 - eta + alpha + 2.0 * beta),
        (1.0 - alpha + beta) * (2.0 * alpha + beta - eta),
        (2.0 * alpha + beta - eta) * (1.0 + alpha + 2.0 * beta - eta),
    )
    if any(abs(value) < 1e-14 for value in denominators):
        raise ZeroDivisionError("equal-amplitude equation denominator is singular")
    first = (
        ((1.0 - alpha) * (1.0 + alpha + beta) - (1.0 - alpha + beta) * eta)
        / denominators[0]
        * cmath.exp(-1j * (2.0 + 2.0 * beta - eta) * t)
    )
    second = (
        (beta * (1.0 + alpha + beta) - (1.0 - alpha + beta) * eta)
        / denominators[1]
        * cmath.exp(1j * (eta - 2.0 * alpha) * t)
    )
    third = (
        ((1.0 + alpha - eta) * eta - beta * (1.0 - alpha - eta))
        / denominators[2]
        * cmath.exp(1j * (2.0 * alpha + 2.0 * beta - eta) * t)
    )
    return first + second + third


def _nelder_mead(
    objective: Callable[[tuple[float, float]], float],
    start: tuple[float, float],
) -> tuple[tuple[float, float], float]:
    """Minimize a two-variable objective with a deterministic simplex."""

    evaluate = objective
    simplex = [start, (start[0] + 0.08, start[1]), (start[0], start[1] + 0.12)]
    values = [float(evaluate(point)) for point in simplex]
    for _ in range(900):
        order = sorted(range(3), key=lambda index: values[index])
        simplex = [simplex[index] for index in order]
        values = [values[index] for index in order]
        spread = max(
            math.hypot(simplex[index][0] - simplex[0][0], simplex[index][1] - simplex[0][1])
            for index in (1, 2)
        )
        if spread < 1e-11 and abs(values[-1] - values[0]) < 1e-16:
            break
        centroid = (
            (simplex[0][0] + simplex[1][0]) / 2.0,
            (simplex[0][1] + simplex[1][1]) / 2.0,
        )
        reflected = (
            centroid[0] + (centroid[0] - simplex[2][0]),
            centroid[1] + (centroid[1] - simplex[2][1]),
        )
        reflected_value = float(evaluate(reflected))
        if reflected_value < values[0]:
            expanded = (
                centroid[0] + 2.0 * (reflected[0] - centroid[0]),
                centroid[1] + 2.0 * (reflected[1] - centroid[1]),
            )
            expanded_value = float(evaluate(expanded))
            if expanded_value < reflected_value:
                simplex[2], values[2] = expanded, expanded_value
            else:
                simplex[2], values[2] = reflected, reflected_value
        elif reflected_value < values[1]:
            simplex[2], values[2] = reflected, reflected_value
        else:
            contracted = (
                centroid[0] + 0.5 * (simplex[2][0] - centroid[0]),
                centroid[1] + 0.5 * (simplex[2][1] - centroid[1]),
            )
            contracted_value = float(evaluate(contracted))
            if contracted_value < values[2]:
                simplex[2], values[2] = contracted, contracted_value
            else:
                for index in (1, 2):
                    simplex[index] = (
                        simplex[0][0] + 0.5 * (simplex[index][0] - simplex[0][0]),
                        simplex[0][1] + 0.5 * (simplex[index][1] - simplex[0][1]),
                    )
                    values[index] = float(evaluate(simplex[index]))
    best = min(range(3), key=lambda index: values[index])
    return simplex[best], values[best]


def _solve_equal_amplitude(
    coord: WeylCoordinate,
    coefficients: tuple[float, float, float],
    duration: float,
    subscheme: Subscheme,
) -> tuple[float, float, float, float, float, float]:
    x, y, z = coord.as_tuple()
    a, b, c = coefficients
    if subscheme == "EA+":
        transformed = (x + c * duration, y + c * duration, c * duration - z)
        eta = (a - b) / (a + c)
        t = (a + c) * duration
        scale_factor = a + c
    else:
        transformed = (x - c * duration, y - c * duration, z - c * duration)
        eta = (a - b) / (a - c)
        t = (a - c) * duration
        scale_factor = a - c
    xp, yp, zp = transformed
    rhs = (
        cmath.exp(1j * (xp - yp - zp))
        - cmath.exp(1j * (yp - xp - zp))
        + cmath.exp(1j * (zp - xp - yp))
    )

    def objective(point: tuple[float, float]) -> float:
        alpha, beta = point
        penalty = 0.0
        if alpha < 0.0:
            penalty += 100.0 * alpha**2
        if alpha > 1.0:
            penalty += 100.0 * (alpha - 1.0) ** 2
        if beta < 0.0:
            penalty += 100.0 * beta**2
        if alpha + beta < eta:
            penalty += 100.0 * (eta - alpha - beta) ** 2
        try:
            residual = _equal_amplitude_lhs(alpha, beta, eta, t) - rhs
        except (ZeroDivisionError, OverflowError, ValueError):
            return 1e12
        return abs(residual) ** 2 + penalty

    starts = [
        (alpha, beta)
        for alpha in (0.0, 0.1, 0.25, 0.4, 0.55, 0.7, 0.85, 1.0)
        for beta in (0.0, 0.05, 0.2, 0.5, 1.0, 2.0, 5.0)
    ]
    ranked_starts = sorted(starts, key=objective)[:14]
    solutions: list[tuple[float, float, float]] = []
    best_value = math.inf
    for start in ranked_starts:
        (alpha, beta), value = _nelder_mead(objective, start)
        best_value = min(best_value, value)
        if not (0.0 <= alpha <= 1.0 and beta >= -1e-9 and alpha + beta >= eta - 1e-9):
            continue
        beta = max(0.0, beta)
        try:
            residual = abs(_equal_amplitude_lhs(alpha, beta, eta, t) - rhs)
        except (ZeroDivisionError, OverflowError, ValueError):
            continue
        if residual > 1e-9:
            continue
        if any(
            abs(alpha - known_alpha) < 1e-5 and abs(beta - known_beta) < 1e-5
            for known_alpha, known_beta, _ in solutions
        ):
            continue
        solutions.append((alpha, beta, residual))

    if not solutions:
        raise ArithmeticError(
            "could not solve the equal-amplitude gate-scheme equation "
            f"(best objective {best_value:.3e})"
        )

    candidates: list[tuple[float, float, float, float, float, float]] = []
    for alpha, beta, _residual in solutions:
        common = math.sqrt(max(0.0, (1.0 - alpha) * beta * (1.0 - eta + alpha + beta)))
        detuning = math.sqrt(max(0.0, alpha * (1.0 + beta) * (alpha + beta - eta)))
        if subscheme == "EA+":
            omega_1, omega_2, delta = 0.0, scale_factor * common, -scale_factor * detuning
        else:
            omega_1, omega_2, delta = scale_factor * common, 0.0, scale_factor * detuning
        penalty = abs(omega_1) + abs(omega_2) + abs(delta)
        candidates.append((penalty, omega_1, omega_2, delta, alpha, beta))
    selected = min(candidates, key=lambda item: item[0])
    _, omega_1, omega_2, delta, alpha, beta = selected
    residual = abs(_equal_amplitude_lhs(alpha, beta, eta, t) - rhs)
    return (omega_1, omega_2, delta, residual, alpha, beta)


def solve_gate_scheme(
    coord: WeylCoordinate,
    coupling: CouplingHamiltonian,
) -> GateSchemePlan:
    """Solve duration and local-drive parameters for a canonical gate.

    Near-identity coordinates are solved as requested; callers that need to
    avoid the control singularity should mirror the gate first and absorb the
    resulting logical SWAP into mapping bookkeeping.
    """

    target = canonicalize_coordinate(coord)
    coefficients = coupling.canonical_coefficients()
    direct, equivalent = _duration_candidates(target, coefficients)
    direct_duration = max(direct)
    equivalent_duration = max(equivalent)
    used_equivalent = equivalent_duration < direct_duration
    if used_equivalent:
        x, y, z = target.as_tuple()
        execution = WeylCoordinate(math.pi / 2.0 - x, y, -z)
        candidates = equivalent
        duration = equivalent_duration
    else:
        execution = target
        candidates = direct
        duration = direct_duration
    subscheme = _SUBSCHEMES[max(range(3), key=lambda index: candidates[index])]

    alpha: float | None = None
    beta: float | None = None
    residual = 0.0
    if duration == 0.0:
        omega_1 = omega_2 = delta = 0.0
        subscheme = "ND"
    elif subscheme == "ND":
        omega_1, omega_2, delta = _solve_no_detuning(execution, coefficients, duration)
    else:
        omega_1, omega_2, delta, residual, alpha, beta = _solve_equal_amplitude(
            execution, coefficients, duration, subscheme
        )

    return GateSchemePlan(
        target_coordinate=target,
        execution_coordinate=execution,
        coupling_coefficients=coefficients,
        duration=duration,
        subscheme=subscheme,
        omega_1=omega_1,
        omega_2=omega_2,
        delta=delta,
        used_equivalent_coordinate=used_equivalent,
        solver_residual=residual,
        alpha=alpha,
        beta=beta,
    )


def gate_scheme_hamiltonian(plan: GateSchemePlan) -> Matrix:
    """Return the total Hamiltonian in the canonical coupling frame."""

    a, b, c = plan.coupling_coefficients
    coupling = add(
        add(scale(kronecker(PAULI_X, PAULI_X), a), scale(kronecker(PAULI_Y, PAULI_Y), b)),
        scale(kronecker(PAULI_Z, PAULI_Z), c),
    )
    drive_1 = add(
        scale(kronecker(PAULI_X, IDENTITY_2), plan.omega_1 + plan.omega_2),
        scale(kronecker(PAULI_Z, IDENTITY_2), plan.delta),
    )
    drive_2 = add(
        scale(kronecker(IDENTITY_2, PAULI_X), plan.omega_1 - plan.omega_2),
        scale(kronecker(IDENTITY_2, PAULI_Z), plan.delta),
    )
    return add(add(coupling, drive_1), drive_2)


def gate_scheme_unitary(plan: GateSchemePlan) -> Matrix:
    """Simulate ``exp(-i duration H)`` for a solved plan.

    The simulated unitary is locally equivalent to the execution coordinate;
    its Weyl coordinate is the validation surface used by the test suite.
    """

    return matrix_exponential(scale(gate_scheme_hamiltonian(plan), -1.0j * plan.duration))
