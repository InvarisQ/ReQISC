"""Coupling Hamiltonian records."""

from __future__ import annotations

import math
from dataclasses import dataclass

from invaris_reqisc.validation.numerical import ensure_finite_real


@dataclass(frozen=True)
class CouplingHamiltonian:
    """Two-qubit coupling ``xx XX + yy YY + zz ZZ``.

    Coefficients are in angular-frequency units consistent with the gate
    durations returned by the microarchitecture solver.  A record describes a
    model Hamiltonian; it is not by itself a calibrated device model.
    """

    xx: float
    yy: float
    zz: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "xx", ensure_finite_real(self.xx, "xx"))
        object.__setattr__(self, "yy", ensure_finite_real(self.yy, "yy"))
        object.__setattr__(self, "zz", ensure_finite_real(self.zz, "zz"))

    @classmethod
    def xy(cls, coupling_strength: float) -> CouplingHamiltonian:
        """Return ``(g/2)(XX + YY)`` for total coupling strength ``g``."""

        strength = ensure_finite_real(coupling_strength, "coupling_strength")
        return cls(strength / 2.0, strength / 2.0, 0.0)

    @classmethod
    def xx_only(cls, coupling_strength: float) -> CouplingHamiltonian:
        """Return ``g XX`` for coupling strength ``g``."""

        strength = ensure_finite_real(coupling_strength, "coupling_strength")
        return cls(strength, 0.0, 0.0)

    def strength(self) -> float:
        """Return Euclidean coupling strength."""

        return math.sqrt(float(self.xx) ** 2 + float(self.yy) ** 2 + float(self.zz) ** 2)

    def as_tuple(self) -> tuple[float, float, float]:
        """Return ``(xx, yy, zz)``."""

        return (float(self.xx), float(self.yy), float(self.zz))

    def canonical_coefficients(self) -> tuple[float, float, float]:
        """Return normal-form coefficients ``(a, b, c)``.

        Local rotations permute the Pauli axes and can change the signs of
        two coupling coefficients at once.  The normal form therefore sorts
        magnitudes as ``a >= b >= abs(c)`` and retains the sign of the
        product ``xx * yy * zz`` in ``c``.
        """

        magnitudes = sorted((abs(value) for value in self.as_tuple()), reverse=True)
        product = float(self.xx) * float(self.yy) * float(self.zz)
        sign = -1.0 if product < 0 else 1.0
        return (magnitudes[0], magnitudes[1], sign * magnitudes[2])

    def coupling_strength_g(self) -> float:
        """Return ``g = a + b + abs(c)`` in canonical coefficients."""

        a, b, c = self.canonical_coefficients()
        return a + b + abs(c)

    def normalized(self) -> CouplingHamiltonian:
        """Return a unit-Euclidean-strength coupling profile."""

        magnitude = self.strength()
        if magnitude == 0.0:
            raise ValueError("cannot normalize a zero-strength coupling")
        return CouplingHamiltonian(
            float(self.xx) / magnitude,
            float(self.yy) / magnitude,
            float(self.zz) / magnitude,
        )
