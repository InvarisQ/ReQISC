import math

import pytest

from invaris_reqisc.gates import (
    KNOWN_GATE_COORDINATES,
    WeylCoordinate,
    canonical_gate_matrix,
    canonicalize_coordinate,
    locally_equivalent,
    weyl_coordinates,
)
from invaris_reqisc.gates.matrix import IDENTITY_2, PAULI_X, kronecker, matmul

CNOT = (
    (1.0 + 0.0j, 0.0j, 0.0j, 0.0j),
    (0.0j, 1.0 + 0.0j, 0.0j, 0.0j),
    (0.0j, 0.0j, 0.0j, 1.0 + 0.0j),
    (0.0j, 0.0j, 1.0 + 0.0j, 0.0j),
)
CZ = (
    (1.0 + 0.0j, 0.0j, 0.0j, 0.0j),
    (0.0j, 1.0 + 0.0j, 0.0j, 0.0j),
    (0.0j, 0.0j, 1.0 + 0.0j, 0.0j),
    (0.0j, 0.0j, 0.0j, -1.0 + 0.0j),
)
ISWAP = (
    (1.0 + 0.0j, 0.0j, 0.0j, 0.0j),
    (0.0j, 0.0j, 1.0j, 0.0j),
    (0.0j, 1.0j, 0.0j, 0.0j),
    (0.0j, 0.0j, 0.0j, 1.0 + 0.0j),
)
SWAP = (
    (1.0 + 0.0j, 0.0j, 0.0j, 0.0j),
    (0.0j, 0.0j, 1.0 + 0.0j, 0.0j),
    (0.0j, 1.0 + 0.0j, 0.0j, 0.0j),
    (0.0j, 0.0j, 0.0j, 1.0 + 0.0j),
)


@pytest.mark.parametrize(
    ("matrix", "expected"),
    [
        (CNOT, KNOWN_GATE_COORDINATES["cnot"]),
        (CZ, KNOWN_GATE_COORDINATES["cz"]),
        (ISWAP, KNOWN_GATE_COORDINATES["iswap"]),
        (SWAP, KNOWN_GATE_COORDINATES["swap"]),
    ],
)
def test_known_gate_coordinates(matrix: object, expected: WeylCoordinate) -> None:
    assert weyl_coordinates(matrix).almost_equal(expected, tolerance=1e-9)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "coordinate",
    [
        WeylCoordinate(0.0, 0.0, 0.0),
        WeylCoordinate(0.6, 0.3, 0.1),
        WeylCoordinate(0.6, 0.3, -0.1),
        WeylCoordinate(math.pi / 4, 0.5, -0.2),
        WeylCoordinate(math.pi / 4, math.pi / 8, 0.0),
    ],
)
def test_canonical_matrix_round_trip(coordinate: WeylCoordinate) -> None:
    extracted = weyl_coordinates(canonical_gate_matrix(coordinate))
    expected = canonicalize_coordinate(coordinate)
    assert extracted.almost_equal(expected, tolerance=1e-9)
    assert extracted.is_in_weyl_chamber(tolerance=1e-9)


def test_local_gates_do_not_change_coordinate() -> None:
    coordinate = WeylCoordinate(0.55, 0.25, -0.05)
    local = kronecker(PAULI_X, IDENTITY_2)
    transformed = matmul(local, canonical_gate_matrix(coordinate))
    assert locally_equivalent(transformed, canonical_gate_matrix(coordinate))


def test_canonicalize_coordinate_folds_period_and_signs() -> None:
    folded = canonicalize_coordinate(WeylCoordinate(0.6 + math.pi / 2, -0.3, -0.1))
    assert folded.almost_equal(WeylCoordinate(0.6, 0.3, 0.1), tolerance=1e-12)


def test_weyl_coordinates_rejects_nonunitary() -> None:
    with pytest.raises(ValueError, match="unitary"):
        weyl_coordinates(((2.0, 0.0, 0.0, 0.0),) * 4)
