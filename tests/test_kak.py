import math
import random

import pytest

from invaris_reqisc.gates import (
    WeylCoordinate,
    canonical_gate_matrix,
    kak_decomposition,
    su2_from_so3,
    su2_rotation,
)
from invaris_reqisc.gates.local import so3_from_su2
from invaris_reqisc.gates.matrix import determinant, kronecker, matmul, scale


def _random_local(generator: random.Random) -> object:
    axis = [generator.gauss(0.0, 1.0) for _ in range(3)]
    return su2_rotation(axis, generator.uniform(-math.pi, math.pi))


@pytest.mark.parametrize(
    "coordinate",
    [
        WeylCoordinate(0.0, 0.0, 0.0),
        WeylCoordinate(0.4, 0.2, 0.1),
        WeylCoordinate(0.6, 0.3, -0.1),
        WeylCoordinate(math.pi / 4, 0.0, 0.0),
        WeylCoordinate(math.pi / 4, math.pi / 4, 0.0),
        WeylCoordinate(math.pi / 4, math.pi / 4, math.pi / 4),
        WeylCoordinate(math.pi / 4, 0.5, -0.2),
    ],
)
def test_kak_decomposition_recovers_local_factors(coordinate: WeylCoordinate) -> None:
    generator = random.Random(20261223)
    for _ in range(8):
        left = (_random_local(generator), _random_local(generator))
        right = (_random_local(generator), _random_local(generator))
        unitary = scale(
            matmul(
                kronecker(left[0], left[1]),  # type: ignore[arg-type]
                matmul(
                    canonical_gate_matrix(coordinate),
                    kronecker(right[0], right[1]),  # type: ignore[arg-type]
                ),
            ),
            complex(math.cos(0.7), math.sin(0.7)),
        )
        decomposition = kak_decomposition(unitary)
        assert decomposition.reconstruction_error(unitary) < 1e-9
        assert decomposition.coordinate.is_in_weyl_chamber(tolerance=1e-9)
        for factor in decomposition.left + decomposition.right:
            assert abs(determinant(factor) - 1.0) < 1e-9


def test_kak_decomposition_rejects_nonunitary() -> None:
    with pytest.raises(ValueError, match="unitary"):
        kak_decomposition(((2.0, 0.0, 0.0, 0.0),) * 4)


def test_su2_so3_round_trip() -> None:
    gate = su2_rotation((1.0, -2.0, 0.5), 1.234)
    recovered = su2_from_so3(so3_from_su2(gate))
    # SU(2) double-covers SO(3), so equality is checked up to sign.
    direct = max(
        abs(gate[row][column] - recovered[row][column]) for row in range(2) for column in range(2)
    )
    negated = max(
        abs(gate[row][column] + recovered[row][column]) for row in range(2) for column in range(2)
    )
    assert min(direct, negated) < 1e-12
