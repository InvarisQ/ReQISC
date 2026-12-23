"""Weyl-coordinate representation for SU(4)-native two-qubit operations."""

from __future__ import annotations

import math
from dataclasses import dataclass

from invaris_reqisc.validation.invariants import validate_weyl_ordering
from invaris_reqisc.validation.numerical import ensure_finite_real, ensure_nonnegative_float


@dataclass(frozen=True)
class WeylCoordinate:
    """Canonical nonlocal coordinates of a two-qubit operation.

    Coordinates use the convention ``Can(x, y, z) = exp(-i(x XX + y YY +
    z ZZ))``.  A coordinate stored in this class is not automatically folded
    into the Weyl chamber; use :meth:`is_in_weyl_chamber` to check the
    canonical region or the canonicalization helper in
    :mod:`invaris_reqisc.gates.canonical` to fold an equivalent coordinate.
    """

    x: float
    y: float
    z: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "x", ensure_finite_real(self.x, "x"))
        object.__setattr__(self, "y", ensure_finite_real(self.y, "y"))
        object.__setattr__(self, "z", ensure_finite_real(self.z, "z"))

    def as_tuple(self) -> tuple[float, float, float]:
        """Return coordinates as ``(x, y, z)``."""

        return (float(self.x), float(self.y), float(self.z))

    def norm_l1(self) -> float:
        """Return the L1 norm used for near-identity screening."""

        return abs(float(self.x)) + abs(float(self.y)) + abs(float(self.z))

    def norm_l2(self) -> float:
        """Return the Euclidean norm of the coordinate tuple."""

        return math.sqrt(float(self.x) ** 2 + float(self.y) ** 2 + float(self.z) ** 2)

    def is_near_identity(self, threshold: float) -> bool:
        """Return whether the L1 coordinate norm is at or below *threshold*.

        The L1 criterion matches the near-identity region used in the
        gate-mirroring construction: small coordinates in every nonlocal
        direction can require disproportionately large local drives when a
        gate is realized in optimal time.
        """

        checked_threshold = ensure_nonnegative_float(threshold, "threshold")
        return self.norm_l1() <= checked_threshold

    def is_in_weyl_chamber(self, *, tolerance: float = 1e-12) -> bool:
        """Return whether the coordinate is in canonical Weyl-chamber form."""

        return validate_weyl_ordering(
            float(self.x), float(self.y), float(self.z), tolerance=tolerance
        )

    def is_in_simple_canonical_region(self) -> bool:
        """Backward-compatible alias for :meth:`is_in_weyl_chamber`."""

        return self.is_in_weyl_chamber()

    def almost_equal(self, other: WeylCoordinate, *, tolerance: float = 1e-9) -> bool:
        """Return whether two coordinates agree componentwise."""

        if tolerance < 0:
            raise ValueError("tolerance must be nonnegative")
        return all(
            abs(left - right) <= tolerance
            for left, right in zip(self.as_tuple(), other.as_tuple(), strict=True)
        )
