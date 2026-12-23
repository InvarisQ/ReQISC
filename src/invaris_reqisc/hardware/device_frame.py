"""Device-frame canonicalization for general two-qubit Hamiltonians.

A general two-qubit Hamiltonian is written as

``H = sum_ij C_ij sigma_i kron sigma_j + h1.sigma kron I + I kron h2.sigma``

plus an identity term.  The coupling tensor ``C`` is decomposed as
``C = R1 diag(a, b, c) R2^T`` with ``R1`` and ``R2`` proper rotations and
``a >= b >= abs(c)``.  If SU(2) gates ``A`` and ``B`` induce those rotations,
then ``F = A kron B`` conjugates the canonical coupling Hamiltonian into the
device coupling Hamiltonian.  A canonical-frame gate-scheme plan can therefore
be executed on the device by rotating its local drive vectors into the device
frame, subtracting any static local fields from the applied drives, and
applying the surrounding local corrections returned here.

The model assumes arbitrary local drive vectors are available.  It does not
claim that a particular device can calibrate those drives, nor does it model
leakage, crosstalk, frequency collisions, or pulse distortion.
"""

from __future__ import annotations

import cmath
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from invaris_reqisc.gates.canonical import canonical_gate_matrix
from invaris_reqisc.gates.kak import kak_decomposition
from invaris_reqisc.gates.local import RotationMatrix, su2_from_so3
from invaris_reqisc.gates.matrix import (
    IDENTITY_2,
    PAULI_X,
    PAULI_Y,
    PAULI_Z,
    Matrix,
    add,
    conjugate_transpose,
    identity,
    kronecker,
    matmul,
    matrix_exponential,
    max_abs_difference,
    real_symmetric_eigendecomposition,
    scale,
)
from invaris_reqisc.gates.weyl import WeylCoordinate
from invaris_reqisc.hardware.hamiltonian import CouplingHamiltonian
from invaris_reqisc.hardware.microarchitecture import (
    GateSchemePlan,
    gate_scheme_unitary,
    solve_gate_scheme,
)

Vector3 = tuple[float, float, float]
Matrix3 = tuple[tuple[float, float, float], ...]
_PAULIS: tuple[Matrix, Matrix, Matrix] = (PAULI_X, PAULI_Y, PAULI_Z)


def _vector3(values: Sequence[float], name: str) -> Vector3:
    if len(values) != 3:
        raise ValueError(f"{name} must contain three components")
    result = tuple(float(value) for value in values)
    if any(not math.isfinite(value) for value in result):
        raise ValueError(f"{name} components must be finite")
    return (result[0], result[1], result[2])


def _matrix3(values: Sequence[Sequence[float]], name: str) -> Matrix3:
    if len(values) != 3 or any(len(row) != 3 for row in values):
        raise ValueError(f"{name} must be 3x3")
    rows = tuple(_vector3(row, name) for row in values)
    return (rows[0], rows[1], rows[2])


@dataclass(frozen=True)
class GeneralTwoQubitHamiltonian:
    """Coupling tensor, static local fields, and identity coefficient."""

    coupling_tensor: Matrix3
    local_fields: tuple[Vector3, Vector3] = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
    identity_coefficient: float = 0.0

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "coupling_tensor", _matrix3(self.coupling_tensor, "coupling_tensor")
        )
        if len(self.local_fields) != 2:
            raise ValueError("local_fields must contain two vectors")
        object.__setattr__(
            self,
            "local_fields",
            (
                _vector3(self.local_fields[0], "local_fields[0]"),
                _vector3(self.local_fields[1], "local_fields[1]"),
            ),
        )
        if not math.isfinite(float(self.identity_coefficient)):
            raise ValueError("identity_coefficient must be finite")
        object.__setattr__(self, "identity_coefficient", float(self.identity_coefficient))

    @classmethod
    def diagonal(
        cls,
        coupling: CouplingHamiltonian,
        *,
        local_fields: tuple[Vector3, Vector3] = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
        identity_coefficient: float = 0.0,
    ) -> GeneralTwoQubitHamiltonian:
        """Build a Hamiltonian from diagonal XX/YY/ZZ coupling coefficients."""

        xx, yy, zz = coupling.as_tuple()
        return cls(
            ((xx, 0.0, 0.0), (0.0, yy, 0.0), (0.0, 0.0, zz)),
            local_fields=local_fields,
            identity_coefficient=identity_coefficient,
        )

    def matrix(self) -> Matrix:
        """Return the full 4x4 Hamiltonian matrix."""

        result = scale(identity(4), self.identity_coefficient)
        for row in range(3):
            for column in range(3):
                coefficient = self.coupling_tensor[row][column]
                if coefficient != 0.0:
                    result = add(
                        result,
                        scale(kronecker(_PAULIS[row], _PAULIS[column]), coefficient),
                    )
        for qubit in range(2):
            for axis in range(3):
                coefficient = self.local_fields[qubit][axis]
                if coefficient == 0.0:
                    continue
                term = (
                    kronecker(_PAULIS[axis], IDENTITY_2)
                    if qubit == 0
                    else kronecker(IDENTITY_2, _PAULIS[axis])
                )
                result = add(result, scale(term, coefficient))
        return result


def _transpose3(matrix: Matrix3) -> Matrix3:
    return (
        (matrix[0][0], matrix[1][0], matrix[2][0]),
        (matrix[0][1], matrix[1][1], matrix[2][1]),
        (matrix[0][2], matrix[1][2], matrix[2][2]),
    )


def _matmul3(left: Matrix3, right: Matrix3) -> Matrix3:
    rows = [
        tuple(
            sum(left[row][inner] * right[inner][column] for inner in range(3))
            for column in range(3)
        )
        for row in range(3)
    ]
    return (
        (rows[0][0], rows[0][1], rows[0][2]),
        (rows[1][0], rows[1][1], rows[1][2]),
        (rows[2][0], rows[2][1], rows[2][2]),
    )


def _determinant3(matrix: Matrix3) -> float:
    return (
        matrix[0][0] * (matrix[1][1] * matrix[2][2] - matrix[1][2] * matrix[2][1])
        - matrix[0][1] * (matrix[1][0] * matrix[2][2] - matrix[1][2] * matrix[2][0])
        + matrix[0][2] * (matrix[1][0] * matrix[2][1] - matrix[1][1] * matrix[2][0])
    )


def _columns_to_matrix(columns: Sequence[Vector3]) -> Matrix3:
    return (
        (columns[0][0], columns[1][0], columns[2][0]),
        (columns[0][1], columns[1][1], columns[2][1]),
        (columns[0][2], columns[1][2], columns[2][2]),
    )


def _complete_orthonormal_basis(columns: list[Vector3 | None]) -> list[Vector3]:
    """Fill missing columns with an orthonormal completion."""

    basis: list[Vector3] = [column for column in columns if column is not None]
    candidates: list[Vector3] = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]
    if len(basis) == 2:
        a, b = basis
        candidates.insert(
            0,
            (
                a[1] * b[2] - a[2] * b[1],
                a[2] * b[0] - a[0] * b[2],
                a[0] * b[1] - a[1] * b[0],
            ),
        )
    for candidate in candidates:
        vector = list(candidate)
        for existing in basis:
            projection = sum(vector[index] * existing[index] for index in range(3))
            for index in range(3):
                vector[index] -= projection * existing[index]
        norm = math.sqrt(sum(value * value for value in vector))
        if norm < 1e-10:
            continue
        basis.append((vector[0] / norm, vector[1] / norm, vector[2] / norm))
        if len(basis) == 3:
            break
    if len(basis) != 3:
        raise ArithmeticError("could not complete an orthonormal basis")
    result: list[Vector3] = []
    used = 0
    for column in columns:
        if column is None:
            # Missing columns take the completion vectors in order; existing
            # columns were placed first in ``basis``.
            existing_count = sum(1 for item in columns if item is not None)
            result.append(basis[existing_count + used])
            used += 1
        else:
            result.append(column)
    return result


def _singular_value_decomposition(
    matrix: Matrix3,
) -> tuple[Matrix3, tuple[float, float, float], Matrix3]:
    """Return ``U, singular_values, V`` with ``matrix = U diag(s) V^T``."""

    gram = _matmul3(_transpose3(matrix), matrix)
    eigenvalues, eigenvector_columns = real_symmetric_eigendecomposition(gram)
    order = sorted(range(3), key=lambda index: eigenvalues[index], reverse=True)
    singular_values = tuple(math.sqrt(max(0.0, eigenvalues[index])) for index in order)
    right_columns = [
        (
            eigenvector_columns[index][0],
            eigenvector_columns[index][1],
            eigenvector_columns[index][2],
        )
        for index in order
    ]
    left_columns: list[Vector3 | None] = []
    for singular_value, right_column in zip(singular_values, right_columns, strict=True):
        if singular_value <= 1e-12:
            left_columns.append(None)
            continue
        image = tuple(
            sum(matrix[row][column] * right_column[column] for column in range(3)) / singular_value
            for row in range(3)
        )
        left_columns.append((image[0], image[1], image[2]))
    completed_left = _complete_orthonormal_basis(left_columns)
    return (
        _columns_to_matrix(completed_left),
        (singular_values[0], singular_values[1], singular_values[2]),
        _columns_to_matrix(right_columns),
    )


@dataclass(frozen=True)
class CouplingFrame:
    """Proper rotations taking canonical coupling axes into a device frame."""

    coefficients: tuple[float, float, float]
    left_rotation: RotationMatrix
    right_rotation: RotationMatrix
    left_frame_gate: Matrix
    right_frame_gate: Matrix

    @property
    def canonical_coupling(self) -> CouplingHamiltonian:
        """Return the canonical diagonal coupling Hamiltonian record."""

        return CouplingHamiltonian(*self.coefficients)

    def device_drive_vector(self, qubit: int, canonical_vector: Sequence[float]) -> Vector3:
        """Rotate a canonical-frame local drive vector into the device frame."""

        if qubit not in (0, 1):
            raise ValueError("qubit must be 0 or 1")
        rotation = self.left_rotation if qubit == 0 else self.right_rotation
        vector = _vector3(canonical_vector, "canonical_vector")
        result = tuple(
            sum(rotation[row][column] * vector[column] for column in range(3)) for row in range(3)
        )
        return (result[0], result[1], result[2])

    def canonical_drive_vector(self, qubit: int, device_vector: Sequence[float]) -> Vector3:
        """Rotate a device-frame local drive vector into the canonical frame."""

        if qubit not in (0, 1):
            raise ValueError("qubit must be 0 or 1")
        rotation = self.left_rotation if qubit == 0 else self.right_rotation
        vector = _vector3(device_vector, "device_vector")
        result = tuple(
            sum(rotation[column][row] * vector[column] for column in range(3)) for row in range(3)
        )
        return (result[0], result[1], result[2])


def canonicalize_coupling_tensor(coupling_tensor: Sequence[Sequence[float]]) -> CouplingFrame:
    """Canonicalize a general coupling tensor into ``a >= b >= abs(c)`` form."""

    tensor = _matrix3(coupling_tensor, "coupling_tensor")
    left_orthogonal, singular_values, right_orthogonal = _singular_value_decomposition(tensor)
    left_sign = 1.0 if _determinant3(left_orthogonal) >= 0.0 else -1.0
    right_sign = 1.0 if _determinant3(right_orthogonal) >= 0.0 else -1.0

    def proper_rotation(orthogonal: Matrix3, sign: float) -> RotationMatrix:
        return (
            (orthogonal[0][0], orthogonal[0][1], sign * orthogonal[0][2]),
            (orthogonal[1][0], orthogonal[1][1], sign * orthogonal[1][2]),
            (orthogonal[2][0], orthogonal[2][1], sign * orthogonal[2][2]),
        )

    left_rotation = proper_rotation(left_orthogonal, left_sign)
    right_rotation = proper_rotation(right_orthogonal, right_sign)
    coefficients = (
        singular_values[0],
        singular_values[1],
        left_sign * right_sign * singular_values[2],
    )
    frame = CouplingFrame(
        coefficients=coefficients,
        left_rotation=left_rotation,
        right_rotation=right_rotation,
        left_frame_gate=su2_from_so3(left_rotation),
        right_frame_gate=su2_from_so3(right_rotation),
    )
    reconstructed = _matmul3(
        left_rotation,
        _matmul3(
            (
                (coefficients[0], 0.0, 0.0),
                (0.0, coefficients[1], 0.0),
                (0.0, 0.0, coefficients[2]),
            ),
            _transpose3(right_rotation),
        ),
    )
    error = max(
        abs(reconstructed[row][column] - tensor[row][column])
        for row in range(3)
        for column in range(3)
    )
    if error > 1e-9:
        raise ArithmeticError("coupling tensor canonicalization check failed")
    return frame


@dataclass(frozen=True)
class DeviceGatePlan:
    """Gate-scheme plan expressed in a general device Hamiltonian frame."""

    hamiltonian: GeneralTwoQubitHamiltonian
    frame: CouplingFrame
    canonical_plan: GateSchemePlan
    applied_drive_vectors: tuple[Vector3, Vector3]
    left_corrections: tuple[Matrix, Matrix]
    right_corrections: tuple[Matrix, Matrix]
    phase_correction: complex

    @property
    def duration(self) -> float:
        """Return the gate duration in inverse coupling units."""

        return self.canonical_plan.duration

    def device_hamiltonian_matrix(self) -> Matrix:
        """Return coupling plus static fields plus applied local drives."""

        result = self.hamiltonian.matrix()
        for qubit in range(2):
            for axis in range(3):
                coefficient = self.applied_drive_vectors[qubit][axis]
                term = (
                    kronecker(_PAULIS[axis], IDENTITY_2)
                    if qubit == 0
                    else kronecker(IDENTITY_2, _PAULIS[axis])
                )
                result = add(result, scale(term, coefficient))
        return result

    def simulated_unitary(self) -> Matrix:
        """Simulate the device-frame evolution before local corrections."""

        return matrix_exponential(scale(self.device_hamiltonian_matrix(), -1.0j * self.duration))

    def corrected_unitary(self) -> Matrix:
        """Return the simulated unitary with surrounding corrections applied."""

        product = matmul(
            kronecker(self.left_corrections[0], self.left_corrections[1]),
            matmul(
                self.simulated_unitary(),
                kronecker(self.right_corrections[0], self.right_corrections[1]),
            ),
        )
        return scale(product, self.phase_correction)

    def reconstruction_error(self, target: Sequence[Sequence[complex]]) -> float:
        """Return the largest entrywise error against a target unitary."""

        from invaris_reqisc.gates.matrix import as_matrix

        return max_abs_difference(self.corrected_unitary(), as_matrix(target, size=4))

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable device-plan record."""

        return {
            "coupling_tensor": self.hamiltonian.coupling_tensor,
            "local_fields": self.hamiltonian.local_fields,
            "identity_coefficient": self.hamiltonian.identity_coefficient,
            "canonical_coefficients": self.frame.coefficients,
            "left_rotation": self.frame.left_rotation,
            "right_rotation": self.frame.right_rotation,
            "canonical_plan": self.canonical_plan.as_dict(),
            "applied_drive_vectors": self.applied_drive_vectors,
            "phase_correction": [self.phase_correction.real, self.phase_correction.imag],
        }


def _solve_device_target(
    target: Matrix,
    hamiltonian: GeneralTwoQubitHamiltonian,
) -> DeviceGatePlan:
    target_decomposition = kak_decomposition(target)
    frame = canonicalize_coupling_tensor(hamiltonian.coupling_tensor)
    canonical_plan = solve_gate_scheme(
        target_decomposition.coordinate,
        frame.canonical_coupling,
    )
    plan_decomposition = kak_decomposition(gate_scheme_unitary(canonical_plan))
    if not plan_decomposition.coordinate.almost_equal(
        target_decomposition.coordinate, tolerance=1e-7
    ):
        raise ArithmeticError("gate-scheme simulation does not match the target coordinate")

    canonical_drive_vectors: tuple[Vector3, Vector3] = (
        (
            canonical_plan.omega_1 + canonical_plan.omega_2,
            0.0,
            canonical_plan.delta,
        ),
        (
            canonical_plan.omega_1 - canonical_plan.omega_2,
            0.0,
            canonical_plan.delta,
        ),
    )
    applied: list[Vector3] = []
    for qubit in range(2):
        total = frame.device_drive_vector(qubit, canonical_drive_vectors[qubit])
        static = hamiltonian.local_fields[qubit]
        applied.append((total[0] - static[0], total[1] - static[1], total[2] - static[2]))

    frame_gates = (frame.left_frame_gate, frame.right_frame_gate)
    left_corrections = tuple(
        matmul(
            target_decomposition.left[qubit],
            matmul(
                conjugate_transpose(plan_decomposition.left[qubit]),
                conjugate_transpose(frame_gates[qubit]),
            ),
        )
        for qubit in range(2)
    )
    right_corrections = tuple(
        matmul(
            frame_gates[qubit],
            matmul(
                conjugate_transpose(plan_decomposition.right[qubit]),
                target_decomposition.right[qubit],
            ),
        )
        for qubit in range(2)
    )
    identity_phase = cmath.exp(-1.0j * hamiltonian.identity_coefficient * canonical_plan.duration)
    phase_correction = target_decomposition.global_phase / (
        plan_decomposition.global_phase * identity_phase
    )
    result = DeviceGatePlan(
        hamiltonian=hamiltonian,
        frame=frame,
        canonical_plan=canonical_plan,
        applied_drive_vectors=(applied[0], applied[1]),
        left_corrections=(left_corrections[0], left_corrections[1]),
        right_corrections=(right_corrections[0], right_corrections[1]),
        phase_correction=phase_correction,
    )
    if result.reconstruction_error(target) > 1e-7:
        raise ArithmeticError("device-frame gate reconstruction check failed")
    return result


def solve_device_gate(
    target: Sequence[Sequence[complex]],
    hamiltonian: GeneralTwoQubitHamiltonian,
) -> DeviceGatePlan:
    """Plan an arbitrary two-qubit unitary under a general device Hamiltonian."""

    from invaris_reqisc.gates.matrix import as_matrix, is_unitary

    matrix = as_matrix(target, size=4)
    if not is_unitary(matrix, tolerance=1e-8):
        raise ValueError("target must be a 4x4 unitary matrix")
    return _solve_device_target(matrix, hamiltonian)


def solve_device_coordinate(
    coordinate: WeylCoordinate,
    hamiltonian: GeneralTwoQubitHamiltonian,
) -> DeviceGatePlan:
    """Plan a canonical gate under a general device Hamiltonian."""

    return _solve_device_target(canonical_gate_matrix(coordinate), hamiltonian)
