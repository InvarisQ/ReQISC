import math

import pytest

from invaris_reqisc.gates import WeylCoordinate, weyl_coordinates
from invaris_reqisc.hardware import (
    CouplingHamiltonian,
    gate_scheme_unitary,
    optimal_duration,
    solve_gate_scheme,
)


def test_coupling_canonical_coefficients_retain_product_sign() -> None:
    coupling = CouplingHamiltonian(-0.2, 0.7, 0.4)
    assert coupling.canonical_coefficients() == pytest.approx((0.7, 0.4, -0.2))
    assert coupling.coupling_strength_g() == pytest.approx(1.3)


def test_cnot_duration_under_xy_coupling() -> None:
    coordinate = WeylCoordinate(math.pi / 4, 0.0, 0.0)
    assert optimal_duration(coordinate, CouplingHamiltonian.xy(2.0)) == pytest.approx(math.pi / 4.0)


def test_iswap_under_xy_coupling_needs_no_local_drives() -> None:
    plan = solve_gate_scheme(
        WeylCoordinate(math.pi / 4, math.pi / 4, 0.0),
        CouplingHamiltonian.xy(1.0),
    )
    assert plan.subscheme == "ND"
    assert plan.omega_1 == pytest.approx(0.0, abs=1e-12)
    assert plan.omega_2 == pytest.approx(0.0, abs=1e-12)
    assert plan.delta == 0.0


@pytest.mark.parametrize(
    ("coordinate", "coupling", "expected_subscheme"),
    [
        (WeylCoordinate(math.pi / 4, 0.0, 0.0), CouplingHamiltonian.xy(1.0), "ND"),
        (WeylCoordinate(0.6, 0.3, 0.1), CouplingHamiltonian.xx_only(1.0), "EA-"),
        (WeylCoordinate(0.6, 0.3, -0.1), CouplingHamiltonian(0.7, 0.4, 0.2), "EA+"),
        (
            WeylCoordinate(math.pi / 4, math.pi / 4, math.pi / 4),
            CouplingHamiltonian.xy(1.0),
            "EA-",
        ),
    ],
)
def test_solved_plan_simulates_to_execution_coordinate(
    coordinate: WeylCoordinate,
    coupling: CouplingHamiltonian,
    expected_subscheme: str,
) -> None:
    plan = solve_gate_scheme(coordinate, coupling)
    assert plan.subscheme == expected_subscheme
    assert plan.solver_residual < 1e-9
    simulated = weyl_coordinates(gate_scheme_unitary(plan))
    assert simulated.almost_equal(plan.execution_coordinate, tolerance=1e-7)


def test_near_identity_plan_exposes_large_drive_requirement() -> None:
    plan = solve_gate_scheme(WeylCoordinate(0.01, 0.0, 0.0), CouplingHamiltonian.xy(1.0))
    assert plan.duration == pytest.approx(0.02)
    assert abs(plan.omega_1) > 50.0


def test_zero_coupling_is_rejected() -> None:
    with pytest.raises(ValueError, match="nonzero"):
        solve_gate_scheme(WeylCoordinate(0.2, 0.1, 0.0), CouplingHamiltonian(0.0, 0.0, 0.0))
