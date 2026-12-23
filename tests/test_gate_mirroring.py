import math

import pytest

from invaris_reqisc.gates import (
    SU4GateRecord,
    WeylCoordinate,
    canonical_gate_matrix,
    mirror_weyl_coordinate,
    mirrored_gate_record,
    should_mirror,
    weyl_coordinates,
)
from invaris_reqisc.gates.matrix import matmul

SWAP = (
    (1.0 + 0.0j, 0.0j, 0.0j, 0.0j),
    (0.0j, 0.0j, 1.0 + 0.0j, 0.0j),
    (0.0j, 1.0 + 0.0j, 0.0j, 0.0j),
    (0.0j, 0.0j, 0.0j, 1.0 + 0.0j),
)


def test_mirror_coordinate_matches_swap_product() -> None:
    coord = WeylCoordinate(0.01, 0.0, 0.0)
    mirrored = mirror_weyl_coordinate(coord)
    expected = weyl_coordinates(matmul(SWAP, canonical_gate_matrix(coord)))
    assert mirrored.almost_equal(expected, tolerance=1e-9)
    assert mirrored.as_tuple() == pytest.approx((math.pi / 4, math.pi / 4, math.pi / 4 - 0.01))


def test_should_mirror_near_identity() -> None:
    assert should_mirror(WeylCoordinate(0.01, 0.0, 0.0), 0.05)
    assert not should_mirror(WeylCoordinate(0.04, 0.04, 0.0), 0.05)


def test_mirrored_gate_record_updates_metadata() -> None:
    gate = SU4GateRecord("g", WeylCoordinate(0.01, 0.0, 0.0), {"a": 1})
    mirrored = mirrored_gate_record(gate, 0.05)
    assert mirrored.name == "g.mirrored"
    assert mirrored.metadata["mirroring_applied"] is True
    assert mirrored.metadata["logical_swap_absorption_required"] is True
    assert mirrored.metadata["original_weyl_coordinate"] == (0.01, 0.0, 0.0)
