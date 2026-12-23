"""Invariant checks for Weyl-chamber coordinates."""

from __future__ import annotations

import math


def validate_weyl_ordering(x: float, y: float, z: float, *, tolerance: float = 1e-12) -> bool:
    """Return whether coordinates lie in the Weyl chamber.

    The convention used throughout the package is

    ``pi/4 >= x >= y >= abs(z)``, with ``z >= 0`` on the ``x = pi/4`` face.
    The boundary condition removes the remaining duplication on that face.
    """

    if tolerance < 0:
        raise ValueError("tolerance must be nonnegative")
    if not all(math.isfinite(value) for value in (x, y, z)):
        return False
    if x > math.pi / 4.0 + tolerance:
        return False
    if x + tolerance < y or y + tolerance < abs(z):
        return False
    if y < -tolerance:
        return False
    return not (abs(x - math.pi / 4.0) <= tolerance and z < -tolerance)
