"""Gate mirroring for near-identity SU(4) operations.

Appending a SWAP to a canonical gate moves its coordinate away from the
identity corner of the Weyl chamber.  The compiler can then absorb the SWAP
into qubit-mapping bookkeeping instead of paying for an additional two-qubit
operation.  The coordinate transformation is

``SWAP Can(x, y, z)`` is locally equivalent to
``Can(pi/4-z, pi/4-y, x-pi/4)`` for ``z >= 0`` and to
``Can(pi/4+z, pi/4-y, pi/4-x)`` for ``z < 0``.
"""

from __future__ import annotations

import math
from dataclasses import replace

from invaris_reqisc.gates.canonical import canonicalize_coordinate
from invaris_reqisc.gates.su4 import SU4GateRecord
from invaris_reqisc.gates.weyl import WeylCoordinate
from invaris_reqisc.validation.numerical import ensure_nonnegative_float


def should_mirror(coord: WeylCoordinate, threshold: float) -> bool:
    """Return whether *coord* is in the near-identity mirroring region.

    The threshold is hardware-dependent: it is the L1 coordinate radius below
    which optimal-time realization would require local drives outside the
    range a device can calibrate reliably.
    """

    checked_threshold = ensure_nonnegative_float(threshold, "threshold")
    return coord.is_near_identity(checked_threshold)


def mirror_weyl_coordinate(coord: WeylCoordinate) -> WeylCoordinate:
    """Return the coordinate of ``SWAP Can(x, y, z)`` in canonical form."""

    canonical = canonicalize_coordinate(coord)
    x, y, z = canonical.as_tuple()
    quarter = math.pi / 4.0
    if z >= 0:
        mirrored = WeylCoordinate(quarter - z, quarter - y, x - quarter)
    else:
        mirrored = WeylCoordinate(quarter + z, quarter - y, quarter - x)
    return canonicalize_coordinate(mirrored)


def mirrored_gate_record(gate: SU4GateRecord, threshold: float) -> SU4GateRecord:
    """Mirror *gate* when it falls inside the near-identity threshold.

    Metadata records the original coordinate and that a logical SWAP must be
    absorbed by mapping bookkeeping.  Gates outside the threshold are
    returned with ``mirroring_applied`` set to ``False``.
    """

    mirrored = should_mirror(gate.weyl_coordinate, threshold)
    metadata = dict(gate.metadata)
    metadata["mirroring_applied"] = mirrored
    if not mirrored:
        return replace(gate, metadata=metadata)
    metadata["original_weyl_coordinate"] = gate.weyl_coordinate.as_tuple()
    metadata["logical_swap_absorption_required"] = True
    return SU4GateRecord(
        name=f"{gate.name}.mirrored",
        weyl_coordinate=mirror_weyl_coordinate(gate.weyl_coordinate),
        metadata=metadata,
    )
