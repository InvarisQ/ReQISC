"""Canonical SU(4) gates and Weyl-coordinate extraction.

The convention is ``Can(x, y, z) = exp(-i(x XX + y YY + z ZZ))``.  Every
two-qubit unitary is locally equivalent to a canonical gate whose coordinate
lies in the Weyl chamber ``pi/4 >= x >= y >= abs(z)``; on the ``x = pi/4``
face the representative with ``z >= 0`` is selected.

Coordinate extraction uses the magic-basis invariant ``M = U_B^T U_B``.  Its
eigenphases determine the nonlocal coordinate without requiring the local
KAK factors.  Recovering those local factors is a separate operation and is
not claimed by this module.
"""

from __future__ import annotations

import cmath
import itertools
import math
from collections.abc import Sequence

from invaris_reqisc.gates.matrix import (
    Matrix,
    as_matrix,
    conjugate_transpose,
    determinant,
    is_unitary,
    matmul,
    scale,
    symmetric_unitary_eigenvalues,
    transpose,
)
from invaris_reqisc.gates.weyl import WeylCoordinate

_MAGIC_BASIS: Matrix = (
    (1.0 / math.sqrt(2.0), 0.0j, 0.0j, 1.0j / math.sqrt(2.0)),
    (0.0j, 1.0j / math.sqrt(2.0), 1.0 / math.sqrt(2.0), 0.0j),
    (0.0j, 1.0j / math.sqrt(2.0), -1.0 / math.sqrt(2.0), 0.0j),
    (1.0 / math.sqrt(2.0), 0.0j, 0.0j, -1.0j / math.sqrt(2.0)),
)

KNOWN_GATE_COORDINATES: dict[str, WeylCoordinate] = {
    "identity": WeylCoordinate(0.0, 0.0, 0.0),
    "cnot": WeylCoordinate(math.pi / 4.0, 0.0, 0.0),
    "cz": WeylCoordinate(math.pi / 4.0, 0.0, 0.0),
    "iswap": WeylCoordinate(math.pi / 4.0, math.pi / 4.0, 0.0),
    "sqrt_iswap": WeylCoordinate(math.pi / 8.0, math.pi / 8.0, 0.0),
    "swap": WeylCoordinate(math.pi / 4.0, math.pi / 4.0, math.pi / 4.0),
    "sqrt_swap": WeylCoordinate(math.pi / 8.0, math.pi / 8.0, math.pi / 8.0),
    "b": WeylCoordinate(math.pi / 4.0, math.pi / 8.0, 0.0),
}


def is_simple_canonical_coordinate(coord: WeylCoordinate) -> bool:
    """Backward-compatible name for the Weyl-chamber membership check."""

    return coord.is_in_weyl_chamber()


def canonical_gate_matrix(coord: WeylCoordinate) -> Matrix:
    """Return ``exp(-i(x XX + y YY + z ZZ))`` for *coord*."""

    x, y, z = coord.as_tuple()
    phase_minus = cmath.exp(-1j * z)
    phase_plus = cmath.exp(1j * z)
    cos_minus = math.cos(x - y)
    sin_minus = math.sin(x - y)
    cos_plus = math.cos(x + y)
    sin_plus = math.sin(x + y)
    return (
        (
            phase_minus * cos_minus,
            0.0j,
            0.0j,
            -1.0j * phase_minus * sin_minus,
        ),
        (
            0.0j,
            phase_plus * cos_plus,
            -1.0j * phase_plus * sin_plus,
            0.0j,
        ),
        (
            0.0j,
            -1.0j * phase_plus * sin_plus,
            phase_plus * cos_plus,
            0.0j,
        ),
        (
            -1.0j * phase_minus * sin_minus,
            0.0j,
            0.0j,
            phase_minus * cos_minus,
        ),
    )


def _fold_coordinate(value: float) -> float:
    """Fold one coordinate by the local-equivalence period ``pi/2``."""

    folded = ((value + math.pi / 4.0) % (math.pi / 2.0)) - math.pi / 4.0
    if abs(folded + math.pi / 4.0) < 1e-12:
        return math.pi / 4.0
    if abs(folded) < 1e-15:
        return 0.0
    return folded


def canonicalize_coordinate(coord: WeylCoordinate) -> WeylCoordinate:
    """Fold an equivalent coordinate into the Weyl chamber.

    The symmetries used are coordinate permutation, shifts by ``pi/2`` in a
    coordinate, and sign changes of an even number of coordinates.  These are
    local-equivalence symmetries of the canonical gate family.
    """

    folded = [_fold_coordinate(value) for value in coord.as_tuple()]
    sign = 1.0
    for value in folded:
        if abs(value) > 1e-12 and value < 0:
            sign = -sign
    magnitudes = sorted((abs(value) for value in folded), reverse=True)
    x, y, z_magnitude = magnitudes
    z = sign * z_magnitude
    if abs(x - math.pi / 4.0) <= 1e-12:
        z = abs(z)
    # Snap values that are only numerical residue at chamber boundaries.
    snapped = tuple(0.0 if abs(value) < 1e-14 else value for value in (x, y, z))
    return WeylCoordinate(snapped[0], snapped[1], snapped[2])


def _angle_difference(left: float, right: float) -> float:
    return (left - right + math.pi) % (2.0 * math.pi) - math.pi


def weyl_coordinates(unitary: Sequence[Sequence[complex]]) -> WeylCoordinate:
    """Extract the Weyl coordinate of a 4x4 two-qubit unitary.

    The input may have any global phase.  It is first scaled into SU(4), then
    transformed to the magic basis.  Eigenphases of ``U_B^T U_B`` are matched
    against the four combinations ``-x+y-z``, ``-x-y+z``, ``x+y+z``, and
    ``x-y-z`` over permutations and ``pi`` phase branches.  Matching over the
    branches is what makes boundary classes such as SWAP unambiguous.
    """

    matrix = as_matrix(unitary, size=4)
    if not is_unitary(matrix, tolerance=1e-8):
        raise ValueError("unitary must be a 4x4 unitary matrix")
    det = determinant(matrix)
    if abs(det) < 1e-12:
        raise ValueError("unitary determinant must be nonzero")
    normalized = scale(matrix, det ** (-0.25))
    magic = matmul(conjugate_transpose(_MAGIC_BASIS), matmul(normalized, _MAGIC_BASIS))
    invariant = matmul(transpose(magic), magic)
    phases = [cmath.phase(value) / 2.0 for value in symmetric_unitary_eigenvalues(invariant)]

    candidates: dict[tuple[float, float, float], WeylCoordinate] = {}
    for permutation in set(itertools.permutations(phases)):
        for offsets in itertools.product((-math.pi, 0.0, math.pi), repeat=4):
            phi = [permutation[index] + offsets[index] for index in range(4)]
            x = (phi[2] + phi[3]) / 2.0
            y = (phi[0] + phi[2]) / 2.0
            z = (phi[2] + phi[1]) / 2.0
            predicted = (-x + y - z, -x - y + z, x + y + z, x - y - z)
            if (
                max(abs(_angle_difference(a, b)) for a, b in zip(predicted, phi, strict=True))
                > 1e-6
            ):
                continue
            candidate = canonicalize_coordinate(WeylCoordinate(x, y, z))
            rounded = tuple(round(value, 9) for value in candidate.as_tuple())
            key = (rounded[0], rounded[1], rounded[2])
            candidates[key] = candidate

    if not candidates:
        raise ArithmeticError("could not extract a Weyl coordinate from the unitary")

    ordered = sorted(candidates.values(), key=lambda item: item.as_tuple())
    # On the x=pi/4 face both signs of z can appear as branch candidates;
    # canonicalize_coordinate already selects z>=0 there, so any remaining
    # duplicates are numerical variants of one class.
    return ordered[0]


def locally_equivalent(
    left: Sequence[Sequence[complex]],
    right: Sequence[Sequence[complex]],
    *,
    tolerance: float = 1e-8,
) -> bool:
    """Return whether two unitaries have the same Weyl coordinate."""

    return weyl_coordinates(left).almost_equal(weyl_coordinates(right), tolerance=tolerance)
