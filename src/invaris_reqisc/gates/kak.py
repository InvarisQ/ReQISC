"""Full KAK decomposition of two-qubit unitaries.

The decomposition returned here has the form

``U = global_phase * (A1 kron A2) Can(x, y, z) (B1 kron B2)``

with every local factor in SU(2) and ``(x, y, z)`` in the Weyl chamber.

The construction works in the magic basis, where local SU(2) factors become
real orthogonal matrices and the canonical gate becomes diagonal.  If
``U_B = O_left D O_right`` in that basis, the invariant ``U_B^T U_B`` equals
``O_right^T D^2 O_right``.  A real eigenbasis of the invariant therefore
recovers ``O_right`` directly, including at degenerate chamber boundaries,
and ``O_left`` follows from the defining equation.  Transforming each
orthogonal factor back from the magic basis gives a rank-one reshaping whose
factors are the two single-qubit gates.
"""

from __future__ import annotations

import cmath
import itertools
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from invaris_reqisc.gates.canonical import canonical_gate_matrix, weyl_coordinates
from invaris_reqisc.gates.matrix import (
    Matrix,
    as_matrix,
    conjugate_transpose,
    determinant,
    is_unitary,
    kronecker,
    matmul,
    max_abs_difference,
    scale,
    symmetric_unitary_eigendecomposition,
    transpose,
)
from invaris_reqisc.gates.weyl import WeylCoordinate

_MAGIC_BASIS: Matrix = (
    (1.0 / math.sqrt(2.0), 0.0j, 0.0j, 1.0j / math.sqrt(2.0)),
    (0.0j, 1.0j / math.sqrt(2.0), 1.0 / math.sqrt(2.0), 0.0j),
    (0.0j, 1.0j / math.sqrt(2.0), -1.0 / math.sqrt(2.0), 0.0j),
    (1.0 / math.sqrt(2.0), 0.0j, 0.0j, -1.0j / math.sqrt(2.0)),
)


@dataclass(frozen=True)
class KAKDecomposition:
    """Local factors, canonical coordinate, and global phase of a 2-qubit gate."""

    coordinate: WeylCoordinate
    left: tuple[Matrix, Matrix]
    right: tuple[Matrix, Matrix]
    global_phase: complex

    def reconstruct(self) -> Matrix:
        """Return the reconstructed two-qubit unitary."""

        product = matmul(
            kronecker(self.left[0], self.left[1]),
            matmul(
                canonical_gate_matrix(self.coordinate),
                kronecker(self.right[0], self.right[1]),
            ),
        )
        return scale(product, self.global_phase)

    def reconstruction_error(self, unitary: Sequence[Sequence[complex]]) -> float:
        """Return the largest entrywise reconstruction error against *unitary*."""

        return max_abs_difference(self.reconstruct(), as_matrix(unitary, size=4))

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable decomposition record."""

        def encode(matrix: Matrix) -> list[list[list[float]]]:
            return [[[value.real, value.imag] for value in row] for row in matrix]

        return {
            "coordinate": self.coordinate.as_tuple(),
            "left": [encode(matrix) for matrix in self.left],
            "right": [encode(matrix) for matrix in self.right],
            "global_phase": [self.global_phase.real, self.global_phase.imag],
        }


def _real_determinant(matrix: Sequence[Sequence[float]]) -> float:
    """Return the determinant of a small real matrix by expansion."""

    size = len(matrix)
    if size == 1:
        return float(matrix[0][0])
    total = 0.0
    for column in range(size):
        minor = [
            [matrix[row][inner] for inner in range(size) if inner != column]
            for row in range(1, size)
        ]
        total += ((-1.0) ** column) * matrix[0][column] * _real_determinant(minor)
    return total


def _tensor_factors(orthogonal: Sequence[Sequence[float]]) -> tuple[Matrix, Matrix]:
    """Split a magic-basis orthogonal factor into two single-qubit gates."""

    complex_orthogonal: Matrix = tuple(tuple(complex(value) for value in row) for row in orthogonal)
    local_product = matmul(
        _MAGIC_BASIS,
        matmul(complex_orthogonal, conjugate_transpose(_MAGIC_BASIS)),
    )
    # Reshape with row index (first output, first input) and column index
    # (second output, second input).  A tensor product becomes rank one.
    reshaped = tuple(
        tuple(
            local_product[2 * (row // 2) + (column // 2)][2 * (row % 2) + (column % 2)]
            for column in range(4)
        )
        for row in range(4)
    )
    pivot_row, pivot_column = max(
        ((row, column) for row in range(4) for column in range(4)),
        key=lambda item: abs(reshaped[item[0]][item[1]]),
    )
    pivot = reshaped[pivot_row][pivot_column]
    if abs(pivot) < 1e-12:
        raise ArithmeticError("local factor extraction encountered a zero tensor product")
    root = cmath.sqrt(pivot)
    first_vector = tuple(reshaped[row][pivot_column] / root for row in range(4))
    second_vector = tuple(reshaped[pivot_row][column] / root for column in range(4))
    first: Matrix = (
        (first_vector[0], first_vector[1]),
        (first_vector[2], first_vector[3]),
    )
    second: Matrix = (
        (second_vector[0], second_vector[1]),
        (second_vector[2], second_vector[3]),
    )
    if max_abs_difference(kronecker(first, second), local_product) > 1e-7:
        raise ArithmeticError("magic-basis factor did not split into local gates")
    return first, second


def _normalize_local_pair(
    pair: tuple[Matrix, Matrix],
) -> tuple[tuple[Matrix, Matrix], complex]:
    """Normalize both factors to SU(2), returning the extracted phase."""

    normalized: list[Matrix] = []
    phase = 1.0 + 0.0j
    for matrix in pair:
        root = cmath.sqrt(determinant(matrix))
        if abs(root) < 1e-12:
            raise ArithmeticError("local factor has zero determinant")
        normalized.append(scale(matrix, 1.0 / root))
        phase *= root
    return (normalized[0], normalized[1]), phase


def kak_decomposition(unitary: Sequence[Sequence[complex]]) -> KAKDecomposition:
    """Decompose a 4x4 two-qubit unitary into local and canonical factors.

    Raises:
        ValueError: If the input is not a 4x4 unitary.
        ArithmeticError: If numerical factor recovery fails its reconstruction
            check.  No approximate decomposition is returned in that case.
    """

    matrix = as_matrix(unitary, size=4)
    if not is_unitary(matrix, tolerance=1e-8):
        raise ValueError("unitary must be a 4x4 unitary matrix")
    det = determinant(matrix)
    if abs(det) < 1e-12:
        raise ValueError("unitary determinant must be nonzero")
    phase = det**0.25
    normalized = scale(matrix, 1.0 / phase)
    coordinate = weyl_coordinates(normalized)

    canonical_magic = matmul(
        conjugate_transpose(_MAGIC_BASIS),
        matmul(canonical_gate_matrix(coordinate), _MAGIC_BASIS),
    )
    diagonal = tuple(canonical_magic[index][index] for index in range(4))
    off_diagonal = max(
        abs(canonical_magic[row][column])
        for row in range(4)
        for column in range(4)
        if row != column
    )
    if off_diagonal > 1e-9:
        raise ArithmeticError("canonical gate is not diagonal in the magic basis")

    magic = matmul(conjugate_transpose(_MAGIC_BASIS), matmul(normalized, _MAGIC_BASIS))
    invariant = matmul(transpose(magic), magic)
    eigenvalues, eigenvector_columns = symmetric_unitary_eigendecomposition(invariant)

    # The canonical representative can differ from the determinant-normalized
    # input by a fourth root of unity.  Its square is the sign seen by the
    # invariant eigenvalues, so both signs are matched explicitly.
    best_permutation: tuple[int, ...] | None = None
    best_sign = 1.0
    best_error = math.inf
    for sign in (1.0, -1.0):
        for permutation in itertools.permutations(range(4)):
            error = sum(
                abs(eigenvalues[permutation[index]] - sign * diagonal[index] ** 2)
                for index in range(4)
            )
            if error < best_error:
                best_error = error
                best_permutation = permutation
                best_sign = sign
    if best_permutation is None or best_error > 1e-6:
        raise ArithmeticError("could not match KAK invariant eigenvalues to the coordinate")
    representative_phase = 1.0 + 0.0j if best_sign > 0.0 else 1.0j

    columns = [list(eigenvector_columns[index]) for index in best_permutation]
    # The two orthogonal factors have the same determinant sign.  Flipping one
    # eigenvector sign flips both, moving the pair from O(4) into SO(4), which
    # is the component that splits into local SU(2) factors.
    column_matrix = [[columns[column][row] for column in range(4)] for row in range(4)]
    if _real_determinant(column_matrix) < 0.0:
        columns[0] = [-value for value in columns[0]]

    right_orthogonal = tuple(tuple(column[row] for row in range(4)) for column in columns)
    # O_left = U_B V D^-1, where V holds the eigenvector columns.
    left_complex = tuple(
        tuple(
            sum(magic[row][inner] * columns[column][inner] for inner in range(4))
            / (representative_phase * diagonal[column])
            for column in range(4)
        )
        for row in range(4)
    )
    if max(abs(value.imag) for row in left_complex for value in row) > 1e-7:
        raise ArithmeticError("left KAK factor is not real in the magic basis")
    left_orthogonal = tuple(tuple(value.real for value in row) for row in left_complex)

    left_pair, left_phase = _normalize_local_pair(_tensor_factors(left_orthogonal))
    right_pair, right_phase = _normalize_local_pair(_tensor_factors(right_orthogonal))
    result = KAKDecomposition(
        coordinate=coordinate,
        left=left_pair,
        right=right_pair,
        global_phase=phase * representative_phase * left_phase * right_phase,
    )
    if result.reconstruction_error(matrix) > 1e-7:
        raise ArithmeticError("KAK reconstruction check failed")
    return result
