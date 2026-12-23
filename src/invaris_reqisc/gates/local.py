"""Single-qubit SU(2) rotations and their SO(3) counterparts."""

from __future__ import annotations

import math
from collections.abc import Sequence

from invaris_reqisc.gates.matrix import Matrix, as_matrix, determinant, is_unitary, scale

Quaternion = tuple[float, float, float, float]
RotationMatrix = tuple[tuple[float, float, float], ...]


def _normalized_quaternion(quaternion: Sequence[float]) -> Quaternion:
    if len(quaternion) != 4:
        raise ValueError("quaternion must contain four components")
    values = tuple(float(value) for value in quaternion)
    if any(not math.isfinite(value) for value in values):
        raise ValueError("quaternion components must be finite")
    norm = math.sqrt(sum(value * value for value in values))
    if norm == 0.0:
        raise ValueError("quaternion must be nonzero")
    return (values[0] / norm, values[1] / norm, values[2] / norm, values[3] / norm)


def su2_from_quaternion(quaternion: Sequence[float]) -> Matrix:
    """Return ``w I - i(x X + y Y + z Z)`` for a unit quaternion."""

    w, x, y, z = _normalized_quaternion(quaternion)
    return (
        (complex(w, -z), complex(-y, -x)),
        (complex(y, -x), complex(w, z)),
    )


def quaternion_from_su2(matrix: Sequence[Sequence[complex]]) -> Quaternion:
    """Extract the unit quaternion representing an SU(2) matrix.

    A U(2) input is first divided by a square root of its determinant, so the
    returned quaternion describes the SU(2) part only.
    """

    checked = as_matrix(matrix, size=2)
    if not is_unitary(checked, tolerance=1e-8):
        raise ValueError("matrix must be a 2x2 unitary")
    det = determinant(checked)
    normalized = scale(checked, det**-0.5)
    a = normalized[0][0]
    b = normalized[0][1]
    return _normalized_quaternion((a.real, -b.imag, -b.real, -a.imag))


def su2_rotation(axis: Sequence[float], angle: float) -> Matrix:
    """Return the SU(2) rotation through *angle* about *axis*."""

    if len(axis) != 3:
        raise ValueError("axis must contain three components")
    values = tuple(float(value) for value in axis)
    if any(not math.isfinite(value) for value in values) or not math.isfinite(angle):
        raise ValueError("axis and angle must be finite")
    norm = math.sqrt(sum(value * value for value in values))
    if norm == 0.0:
        raise ValueError("axis must be nonzero")
    sine = math.sin(angle / 2.0) / norm
    return su2_from_quaternion(
        (math.cos(angle / 2.0), sine * values[0], sine * values[1], sine * values[2])
    )


def rotation_x(angle: float) -> Matrix:
    """Return an SU(2) rotation about the x axis."""

    return su2_rotation((1.0, 0.0, 0.0), angle)


def rotation_y(angle: float) -> Matrix:
    """Return an SU(2) rotation about the y axis."""

    return su2_rotation((0.0, 1.0, 0.0), angle)


def rotation_z(angle: float) -> Matrix:
    """Return an SU(2) rotation about the z axis."""

    return su2_rotation((0.0, 0.0, 1.0), angle)


def so3_from_quaternion(quaternion: Sequence[float]) -> RotationMatrix:
    """Return the SO(3) rotation induced by conjugation with an SU(2) gate."""

    w, x, y, z = _normalized_quaternion(quaternion)
    return (
        (1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - w * z), 2.0 * (x * z + w * y)),
        (2.0 * (x * y + w * z), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - w * x)),
        (2.0 * (x * z - w * y), 2.0 * (y * z + w * x), 1.0 - 2.0 * (x * x + y * y)),
    )


def so3_from_su2(matrix: Sequence[Sequence[complex]]) -> RotationMatrix:
    """Return the SO(3) rotation induced by an SU(2) matrix."""

    return so3_from_quaternion(quaternion_from_su2(matrix))


def quaternion_from_so3(rotation: Sequence[Sequence[float]]) -> Quaternion:
    """Extract a unit quaternion from a proper 3x3 rotation matrix."""

    if len(rotation) != 3 or any(len(row) != 3 for row in rotation):
        raise ValueError("rotation must be 3x3")
    r = [[float(rotation[row][column]) for column in range(3)] for row in range(3)]
    if any(not math.isfinite(value) for row in r for value in row):
        raise ValueError("rotation entries must be finite")
    # Validate orthogonality and orientation before extracting an axis.
    for left in range(3):
        for right in range(3):
            dot = sum(r[row][left] * r[row][right] for row in range(3))
            expected = 1.0 if left == right else 0.0
            if abs(dot - expected) > 1e-7:
                raise ValueError("rotation must be orthogonal")
    det = (
        r[0][0] * (r[1][1] * r[2][2] - r[1][2] * r[2][1])
        - r[0][1] * (r[1][0] * r[2][2] - r[1][2] * r[2][0])
        + r[0][2] * (r[1][0] * r[2][1] - r[1][1] * r[2][0])
    )
    if abs(det - 1.0) > 1e-7:
        raise ValueError("rotation must have determinant +1")

    trace = r[0][0] + r[1][1] + r[2][2]
    if trace > 0.0:
        scale_factor = math.sqrt(trace + 1.0) * 2.0
        quaternion = (
            0.25 * scale_factor,
            (r[2][1] - r[1][2]) / scale_factor,
            (r[0][2] - r[2][0]) / scale_factor,
            (r[1][0] - r[0][1]) / scale_factor,
        )
    elif r[0][0] > r[1][1] and r[0][0] > r[2][2]:
        scale_factor = math.sqrt(1.0 + r[0][0] - r[1][1] - r[2][2]) * 2.0
        quaternion = (
            (r[2][1] - r[1][2]) / scale_factor,
            0.25 * scale_factor,
            (r[0][1] + r[1][0]) / scale_factor,
            (r[0][2] + r[2][0]) / scale_factor,
        )
    elif r[1][1] > r[2][2]:
        scale_factor = math.sqrt(1.0 + r[1][1] - r[0][0] - r[2][2]) * 2.0
        quaternion = (
            (r[0][2] - r[2][0]) / scale_factor,
            (r[0][1] + r[1][0]) / scale_factor,
            0.25 * scale_factor,
            (r[1][2] + r[2][1]) / scale_factor,
        )
    else:
        scale_factor = math.sqrt(1.0 + r[2][2] - r[0][0] - r[1][1]) * 2.0
        quaternion = (
            (r[1][0] - r[0][1]) / scale_factor,
            (r[0][2] + r[2][0]) / scale_factor,
            (r[1][2] + r[2][1]) / scale_factor,
            0.25 * scale_factor,
        )
    return _normalized_quaternion(quaternion)


def su2_from_so3(rotation: Sequence[Sequence[float]]) -> Matrix:
    """Return an SU(2) matrix inducing the given SO(3) rotation."""

    return su2_from_quaternion(quaternion_from_so3(rotation))
