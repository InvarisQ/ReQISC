import math
import random

import pytest

from invaris_reqisc.gates import WeylCoordinate, canonical_gate_matrix, su2_rotation
from invaris_reqisc.gates.matrix import kronecker, matmul, scale
from invaris_reqisc.hardware import (
    GeneralTwoQubitHamiltonian,
    canonicalize_coupling_tensor,
    solve_device_coordinate,
    solve_device_gate,
)


def test_coupling_tensor_canonicalization_orders_coefficients() -> None:
    frame = canonicalize_coupling_tensor(((0.1, 0.4, -0.2), (0.3, -0.5, 0.1), (0.2, 0.0, 0.6)))
    a, b, c = frame.coefficients
    assert a >= b >= abs(c)


def test_device_gate_plan_reconstructs_target_with_static_fields() -> None:
    generator = random.Random(99)
    coupling = tuple(tuple(generator.gauss(0.0, 0.45) for _ in range(3)) for _ in range(3))
    hamiltonian = GeneralTwoQubitHamiltonian(
        coupling,  # type: ignore[arg-type]
        local_fields=((0.1, -0.2, 0.05), (-0.03, 0.04, 0.2)),
        identity_coefficient=0.07,
    )

    def local() -> object:
        return su2_rotation(
            [generator.gauss(0.0, 1.0) for _ in range(3)],
            generator.uniform(-math.pi, math.pi),
        )

    target = scale(
        matmul(
            kronecker(local(), local()),  # type: ignore[arg-type]
            matmul(
                canonical_gate_matrix(WeylCoordinate(0.55, 0.25, -0.05)),
                kronecker(local(), local()),  # type: ignore[arg-type]
            ),
        ),
        complex(math.cos(-0.4), math.sin(-0.4)),
    )
    plan = solve_device_gate(target, hamiltonian)
    assert plan.reconstruction_error(target) < 1e-8
    assert plan.duration > 0.0
    assert plan.as_dict()["canonical_coefficients"] == plan.frame.coefficients


def test_device_coordinate_plan_reconstructs_canonical_gate() -> None:
    hamiltonian = GeneralTwoQubitHamiltonian(
        ((0.0, 0.5, 0.1), (0.5, 0.0, -0.2), (0.1, -0.2, 0.3)),
        local_fields=((0.0, 0.1, 0.0), (0.2, 0.0, 0.0)),
    )
    coordinate = WeylCoordinate(math.pi / 4, 0.0, 0.0)
    plan = solve_device_coordinate(coordinate, hamiltonian)
    assert plan.reconstruction_error(canonical_gate_matrix(coordinate)) < 1e-8


def test_general_hamiltonian_rejects_bad_tensor_shape() -> None:
    with pytest.raises(ValueError, match="3x3"):
        GeneralTwoQubitHamiltonian(((1.0, 0.0), (0.0, 1.0)))  # type: ignore[arg-type]
