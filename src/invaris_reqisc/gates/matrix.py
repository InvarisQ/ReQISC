"""Small dense-matrix helpers for two-qubit gate mathematics.

The core package intentionally depends only on the Python standard library.
Matrices are represented as immutable tuples of rows so that public results
can be compared, hashed by identity of their container, and serialized by
callers without a numerical-array dependency.
"""

from __future__ import annotations

import cmath
import math
from collections.abc import Sequence

Matrix = tuple[tuple[complex, ...], ...]

IDENTITY_2: Matrix = ((1.0 + 0.0j, 0.0j), (0.0j, 1.0 + 0.0j))
PAULI_X: Matrix = ((0.0j, 1.0 + 0.0j), (1.0 + 0.0j, 0.0j))
PAULI_Y: Matrix = ((0.0j, -1.0j), (1.0j, 0.0j))
PAULI_Z: Matrix = ((1.0 + 0.0j, 0.0j), (0.0j, -1.0 + 0.0j))


def as_matrix(rows: Sequence[Sequence[complex]], *, size: int | None = None) -> Matrix:
    """Validate and convert *rows* to an immutable square matrix."""

    matrix = tuple(tuple(complex(value) for value in row) for row in rows)
    if not matrix:
        raise ValueError("matrix must not be empty")
    width = len(matrix[0])
    if width == 0 or any(len(row) != width for row in matrix):
        raise ValueError("matrix rows must have a consistent nonzero width")
    if len(matrix) != width:
        raise ValueError("matrix must be square")
    if size is not None and len(matrix) != size:
        raise ValueError(f"matrix must be {size}x{size}")
    if any(
        not (math.isfinite(value.real) and math.isfinite(value.imag))
        for row in matrix
        for value in row
    ):
        raise ValueError("matrix entries must be finite")
    return matrix


def identity(size: int) -> Matrix:
    """Return the identity matrix of the requested size."""

    if size <= 0:
        raise ValueError("size must be positive")
    return tuple(
        tuple(1.0 + 0.0j if row == column else 0.0j for column in range(size))
        for row in range(size)
    )


def transpose(matrix: Matrix) -> Matrix:
    """Return the transpose, without conjugation."""

    checked = as_matrix(matrix)
    return tuple(
        tuple(checked[row][column] for row in range(len(checked))) for column in range(len(checked))
    )


def conjugate_transpose(matrix: Matrix) -> Matrix:
    """Return the Hermitian conjugate."""

    checked = as_matrix(matrix)
    return tuple(
        tuple(checked[row][column].conjugate() for row in range(len(checked)))
        for column in range(len(checked))
    )


def matmul(left: Matrix, right: Matrix) -> Matrix:
    """Multiply two square matrices of the same size."""

    a = as_matrix(left)
    b = as_matrix(right)
    if len(a) != len(b):
        raise ValueError("matrices must have the same size")
    size = len(a)
    return tuple(
        tuple(
            sum(a[row][inner] * b[inner][column] for inner in range(size)) for column in range(size)
        )
        for row in range(size)
    )


def kronecker(left: Matrix, right: Matrix) -> Matrix:
    """Return the Kronecker product ``left ⊗ right``."""

    a = as_matrix(left)
    b = as_matrix(right)
    return tuple(
        tuple(
            a[row_a][column_a] * b[row_b][column_b]
            for column_a in range(len(a))
            for column_b in range(len(b))
        )
        for row_a in range(len(a))
        for row_b in range(len(b))
    )


def scale(matrix: Matrix, factor: complex) -> Matrix:
    """Multiply every matrix entry by *factor*."""

    checked = as_matrix(matrix)
    return tuple(tuple(factor * value for value in row) for row in checked)


def add(left: Matrix, right: Matrix) -> Matrix:
    """Add two matrices of the same size."""

    a = as_matrix(left)
    b = as_matrix(right)
    if len(a) != len(b):
        raise ValueError("matrices must have the same size")
    return tuple(
        tuple(a[row][column] + b[row][column] for column in range(len(a))) for row in range(len(a))
    )


def trace(matrix: Matrix) -> complex:
    """Return the matrix trace."""

    checked = as_matrix(matrix)
    return sum(checked[index][index] for index in range(len(checked)))


def determinant(matrix: Matrix) -> complex:
    """Return the determinant using Gaussian elimination with partial pivoting."""

    checked = as_matrix(matrix)
    size = len(checked)
    work = [list(row) for row in checked]
    result = 1.0 + 0.0j
    sign = 1.0
    for column in range(size):
        pivot = max(range(column, size), key=lambda row: abs(work[row][column]))
        if abs(work[pivot][column]) < 1e-15:
            return 0.0j
        if pivot != column:
            work[column], work[pivot] = work[pivot], work[column]
            sign = -sign
        pivot_value = work[column][column]
        result *= pivot_value
        for row in range(column + 1, size):
            factor = work[row][column] / pivot_value
            if factor == 0:
                continue
            for inner in range(column, size):
                work[row][inner] -= factor * work[column][inner]
    return sign * result


def frobenius_norm(matrix: Matrix) -> float:
    """Return the Frobenius norm."""

    checked = as_matrix(matrix)
    return math.sqrt(sum(abs(value) ** 2 for row in checked for value in row))


def max_abs_difference(left: Matrix, right: Matrix) -> float:
    """Return the largest entrywise absolute difference."""

    a = as_matrix(left)
    b = as_matrix(right)
    if len(a) != len(b):
        raise ValueError("matrices must have the same size")
    return max(
        abs(a[row][column] - b[row][column]) for row in range(len(a)) for column in range(len(a))
    )


def is_unitary(matrix: Matrix, *, tolerance: float = 1e-9) -> bool:
    """Return whether *matrix* is unitary within *tolerance*."""

    checked = as_matrix(matrix)
    product = matmul(conjugate_transpose(checked), checked)
    return max_abs_difference(product, identity(len(checked))) <= tolerance


def matrix_exponential(matrix: Matrix) -> Matrix:
    """Compute a small matrix exponential by scaling and squaring.

    This is intended for the 4x4 Hamiltonians used by the gate-scheme solver,
    not as a general-purpose replacement for a numerical linear-algebra
    library.
    """

    checked = as_matrix(matrix)
    size = len(checked)
    norm = frobenius_norm(checked)
    scaling = 0
    while norm / (2**scaling) > 0.5:
        scaling += 1
    scaled = scale(checked, 1.0 / (2**scaling))
    result = identity(size)
    term = identity(size)
    for order in range(1, 80):
        term = scale(matmul(term, scaled), 1.0 / order)
        result = add(result, term)
        if frobenius_norm(term) < 1e-16:
            break
    for _ in range(scaling):
        result = matmul(result, result)
    return result


def characteristic_polynomial(matrix: Matrix) -> tuple[complex, ...]:
    """Return coefficients from highest to constant term.

    The Faddeev-LeVerrier recurrence is stable enough for the small unitary
    matrices used here and avoids introducing an eigenvalue dependency.
    """

    checked = as_matrix(matrix)
    size = len(checked)
    coefficients: list[complex] = [1.0 + 0.0j]
    auxiliary: Matrix = tuple(tuple(0.0j for _ in range(size)) for _ in range(size))
    for order in range(1, size + 1):
        shifted = add(auxiliary, scale(identity(size), coefficients[-1]))
        auxiliary = matmul(checked, shifted)
        coefficients.append(-trace(auxiliary) / order)
    return tuple(coefficients)


def polynomial_roots(coefficients: Sequence[complex]) -> tuple[complex, ...]:
    """Find polynomial roots with the Durand-Kerner iteration.

    Coefficients are ordered from highest degree to constant term.  The
    routine is used for degree-four characteristic polynomials whose roots
    lie on the unit circle.
    """

    coeffs = tuple(complex(value) for value in coefficients)
    if len(coeffs) < 2 or coeffs[0] == 0:
        raise ValueError("coefficients must describe a nonconstant polynomial")
    degree = len(coeffs) - 1
    normalized = tuple(value / coeffs[0] for value in coeffs)
    radius = 1.0 + max(abs(value) for value in normalized[1:])
    roots = [
        radius * cmath.exp(1j * (0.4 + 2.0 * math.pi * index / degree)) for index in range(degree)
    ]

    def evaluate(value: complex) -> complex:
        result = 0.0j
        for coefficient in normalized:
            result = result * value + coefficient
        return result

    for _ in range(1000):
        largest_update = 0.0
        updated = list(roots)
        for index, root in enumerate(roots):
            denominator = 1.0 + 0.0j
            for other_index, other in enumerate(roots):
                if other_index != index:
                    denominator *= root - other
            if abs(denominator) < 1e-30:
                denominator = 1e-30 + 0.0j
            correction = evaluate(root) / denominator
            updated[index] = root - correction
            largest_update = max(largest_update, abs(correction))
        roots = updated
        if largest_update < 1e-13:
            break
    return tuple(roots)


def eigenvalues(matrix: Matrix) -> tuple[complex, ...]:
    """Return eigenvalues of a small square matrix."""

    return polynomial_roots(characteristic_polynomial(matrix))


def _real_jacobi_eigendecomposition(
    matrix: Sequence[Sequence[float]],
) -> tuple[tuple[float, ...], tuple[tuple[float, ...], ...]]:
    """Diagonalize a real symmetric matrix by cyclic Jacobi rotations.

    Returns eigenvalues and eigenvector columns.  This specialized routine is
    used for the real and imaginary parts of a complex symmetric unitary,
    which commute and therefore share an orthogonal eigenbasis.
    """

    size = len(matrix)
    work = [[float(matrix[row][column]) for column in range(size)] for row in range(size)]
    vectors = [[1.0 if row == column else 0.0 for column in range(size)] for row in range(size)]
    for _ in range(100):
        off_diagonal = math.sqrt(
            sum(
                work[row][column] ** 2
                for row in range(size)
                for column in range(size)
                if row != column
            )
        )
        if off_diagonal < 1e-14:
            break
        for p in range(size - 1):
            for q in range(p + 1, size):
                apq = work[p][q]
                if abs(apq) < 1e-15:
                    continue
                theta = (work[q][q] - work[p][p]) / (2.0 * apq)
                sign = 1.0 if theta >= 0 else -1.0
                t = sign / (abs(theta) + math.sqrt(theta * theta + 1.0))
                c = 1.0 / math.sqrt(t * t + 1.0)
                s = t * c
                for k in range(size):
                    akp = work[k][p]
                    akq = work[k][q]
                    work[k][p] = c * akp - s * akq
                    work[k][q] = s * akp + c * akq
                for k in range(size):
                    apk = work[p][k]
                    aqk = work[q][k]
                    work[p][k] = c * apk - s * aqk
                    work[q][k] = s * apk + c * aqk
                for k in range(size):
                    vkp = vectors[k][p]
                    vkq = vectors[k][q]
                    vectors[k][p] = c * vkp - s * vkq
                    vectors[k][q] = s * vkp + c * vkq
    eigenvalues_out = tuple(work[index][index] for index in range(size))
    columns = tuple(tuple(vectors[row][column] for row in range(size)) for column in range(size))
    return eigenvalues_out, columns


def real_symmetric_eigendecomposition(
    matrix: Sequence[Sequence[float]],
) -> tuple[tuple[float, ...], tuple[tuple[float, ...], ...]]:
    """Return eigenvalues and eigenvector columns of a real symmetric matrix."""

    size = len(matrix)
    if size == 0 or any(len(row) != size for row in matrix):
        raise ValueError("matrix must be nonempty and square")
    if any(
        abs(float(matrix[row][column]) - float(matrix[column][row])) > 1e-9
        for row in range(size)
        for column in range(size)
    ):
        raise ValueError("matrix must be symmetric")
    return _real_jacobi_eigendecomposition(matrix)


def symmetric_unitary_eigendecomposition(
    matrix: Matrix,
) -> tuple[tuple[complex, ...], tuple[tuple[float, ...], ...]]:
    """Return eigenvalues and real eigenvector columns of a symmetric unitary.

    Writing ``M = A + iB`` gives real symmetric ``A`` and ``B``.  Unitarity
    plus symmetry implies that they commute, so a shared real orthogonal
    eigenbasis exists.  Degenerate eigenspaces of ``A`` are resolved by
    diagonalizing ``B`` inside each cluster; this avoids the poor root
    separation that polynomial solvers exhibit at high-symmetry gates.
    """

    checked = as_matrix(matrix)
    size = len(checked)
    if max_abs_difference(checked, transpose(checked)) > 1e-8:
        raise ValueError("matrix must be complex symmetric")
    if not is_unitary(checked, tolerance=1e-8):
        raise ValueError("matrix must be unitary")
    real_part = [[checked[row][column].real for column in range(size)] for row in range(size)]
    imag_part = [[checked[row][column].imag for column in range(size)] for row in range(size)]
    real_values, columns = _real_jacobi_eigendecomposition(real_part)
    column_list = [list(column) for column in columns]

    order = sorted(range(size), key=lambda index: real_values[index])
    clusters: list[list[int]] = []
    for index in order:
        if clusters and abs(real_values[index] - real_values[clusters[-1][0]]) < 1e-9:
            clusters[-1].append(index)
        else:
            clusters.append([index])

    for cluster in clusters:
        if len(cluster) < 2:
            continue
        submatrix = [
            [
                sum(
                    column_list[left][row] * imag_part[row][inner] * column_list[right][inner]
                    for row in range(size)
                    for inner in range(size)
                )
                for right in cluster
            ]
            for left in cluster
        ]
        _, rotations = _real_jacobi_eigendecomposition(submatrix)
        rotated: list[list[float]] = []
        for rotation in rotations:
            vector = [0.0] * size
            for coefficient, column_index in zip(rotation, cluster, strict=True):
                for row in range(size):
                    vector[row] += coefficient * column_list[column_index][row]
            rotated.append(vector)
        for column_index, vector in zip(cluster, rotated, strict=True):
            column_list[column_index] = vector

    result: list[complex] = []
    for index, vector in enumerate(column_list):
        imag_value = sum(
            vector[row] * imag_part[row][column] * vector[column]
            for row in range(size)
            for column in range(size)
        )
        value = complex(real_values[index], imag_value)
        if abs(value) > 0:
            value /= abs(value)
        result.append(value)
    eigenvectors = tuple(tuple(vector) for vector in column_list)
    return tuple(result), eigenvectors


def symmetric_unitary_eigenvalues(matrix: Matrix) -> tuple[complex, ...]:
    """Return eigenvalues of a complex symmetric unitary matrix."""

    values, _ = symmetric_unitary_eigendecomposition(matrix)
    return values
