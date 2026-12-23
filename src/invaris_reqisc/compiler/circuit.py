"""Canonical-gate circuit records and structural analysis.

A circuit here is a sequence of two-qubit canonical operations.  One-qubit
gates are not represented; when adjacent canonical gates on the same pair are
fused, the product matrix is formed explicitly and its Weyl coordinate is
extracted, so the fusion does not assume that coordinates add componentwise.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from invaris_reqisc.gates.canonical import canonical_gate_matrix, weyl_coordinates
from invaris_reqisc.gates.matrix import matmul
from invaris_reqisc.gates.mirroring import mirror_weyl_coordinate
from invaris_reqisc.gates.weyl import WeylCoordinate


@dataclass(frozen=True)
class CanonicalGate:
    """A two-qubit canonical operation on an ordered qubit pair."""

    name: str
    qubits: tuple[int, int]
    coordinate: WeylCoordinate
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("name must be a non-empty string")
        if len(self.qubits) != 2 or self.qubits[0] == self.qubits[1]:
            raise ValueError("qubits must contain two distinct qubit indices")
        if any(
            isinstance(qubit, bool) or not isinstance(qubit, int) or qubit < 0
            for qubit in self.qubits
        ):
            raise ValueError("qubit indices must be nonnegative integers")
        if not isinstance(self.coordinate, WeylCoordinate):
            raise TypeError("coordinate must be a WeylCoordinate")
        if not isinstance(self.metadata, dict):
            raise TypeError("metadata must be a dictionary")

    @property
    def pair(self) -> frozenset[int]:
        """Return the unordered qubit pair."""

        return frozenset(self.qubits)

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable gate record."""

        return {
            "name": self.name,
            "qubits": self.qubits,
            "coordinate": self.coordinate.as_tuple(),
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class CircuitBlock:
    """A contiguous block of gates spanning at most a chosen width."""

    gate_indices: tuple[int, ...]
    qubits: tuple[int, ...]
    gate_count: int

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable block record."""

        return {
            "gate_indices": self.gate_indices,
            "qubits": self.qubits,
            "gate_count": self.gate_count,
        }


def fuse_adjacent_same_pair(
    gates: Sequence[CanonicalGate],
    *,
    identity_tolerance: float = 1e-12,
) -> tuple[CanonicalGate, ...]:
    """Fuse adjacent canonical gates acting on the same qubit pair.

    This is the first tier of hierarchical synthesis: a sequence of two-qubit
    blocks on one pair becomes one SU(4) operation.  Fused identity-class
    operations are removed.  Non-adjacent gates are never reordered here.
    """

    if identity_tolerance < 0:
        raise ValueError("identity_tolerance must be nonnegative")
    fused: list[CanonicalGate] = []
    for gate in gates:
        if fused and fused[-1].pair == gate.pair:
            previous = fused.pop()
            product = matmul(
                canonical_gate_matrix(gate.coordinate),
                canonical_gate_matrix(previous.coordinate),
            )
            coordinate = weyl_coordinates(product)
            if coordinate.norm_l1() <= identity_tolerance:
                continue
            fused.append(
                CanonicalGate(
                    name=f"{previous.name}+{gate.name}",
                    qubits=previous.qubits,
                    coordinate=coordinate,
                    metadata={"fused_from": (previous.name, gate.name)},
                )
            )
        elif gate.coordinate.norm_l1() > identity_tolerance:
            fused.append(gate)
    return tuple(fused)


def partition_circuit_blocks(
    gates: Sequence[CanonicalGate],
    *,
    max_width: int = 3,
) -> tuple[CircuitBlock, ...]:
    """Partition a gate sequence into contiguous blocks of bounded width.

    The default width of three follows the synthesis granularity used for
    three-qubit intermediate representations: wide enough to expose local
    optimization opportunities without the exponential cost of four-qubit
    approximate synthesis.
    """

    if max_width < 2:
        raise ValueError("max_width must be at least 2")
    blocks: list[CircuitBlock] = []
    current_indices: list[int] = []
    current_qubits: set[int] = set()
    for index, gate in enumerate(gates):
        candidate_qubits = current_qubits | set(gate.qubits)
        if current_indices and len(candidate_qubits) > max_width:
            blocks.append(
                CircuitBlock(
                    gate_indices=tuple(current_indices),
                    qubits=tuple(sorted(current_qubits)),
                    gate_count=len(current_indices),
                )
            )
            current_indices = []
            current_qubits = set()
            candidate_qubits = set(gate.qubits)
        current_indices.append(index)
        current_qubits = candidate_qubits
    if current_indices:
        blocks.append(
            CircuitBlock(
                gate_indices=tuple(current_indices),
                qubits=tuple(sorted(current_qubits)),
                gate_count=len(current_indices),
            )
        )
    return tuple(blocks)


def partition_compactness(blocks: Sequence[CircuitBlock]) -> float:
    """Return a concentration score for a partition in ``[0, 1]``.

    The score is ``sum(count_i^2) / (total * max(count_i))``.  It is high
    when gates concentrate into a few synthesis-ready blocks and lower when
    they are spread evenly across sparse blocks.  It is a repository-defined
    operationalization of the qualitative compactness objective, not a
    performance claim.
    """

    total = sum(block.gate_count for block in blocks)
    if total == 0:
        return 0.0
    largest = max(block.gate_count for block in blocks)
    return sum(block.gate_count**2 for block in blocks) / (total * largest)


def su4_lower_bound(qubit_count: int) -> int:
    """Return ``ceil((4^n - 3n - 1) / 9)`` for SU(4)-basis synthesis."""

    if qubit_count < 0:
        raise ValueError("qubit_count must be nonnegative")
    if qubit_count < 2:
        return 0
    return int(math.ceil((4**qubit_count - 3 * qubit_count - 1) / 9))


def cnot_lower_bound(qubit_count: int) -> int:
    """Return ``ceil((4^n - 3n - 1) / 4)`` for CNOT-basis synthesis."""

    if qubit_count < 0:
        raise ValueError("qubit_count must be nonnegative")
    if qubit_count < 2:
        return 0
    return int(math.ceil((4**qubit_count - 3 * qubit_count - 1) / 4))


def two_qubit_depth(gates: Sequence[CanonicalGate]) -> int:
    """Return greedy two-qubit depth under qubit exclusivity."""

    available_at: dict[int, int] = {}
    depth = 0
    for gate in gates:
        layer = max(available_at.get(qubit, 0) for qubit in gate.qubits) + 1
        for qubit in gate.qubits:
            available_at[qubit] = layer
        depth = max(depth, layer)
    return depth


def distinct_coordinates(
    gates: Iterable[CanonicalGate],
    *,
    precision: int = 10,
) -> tuple[tuple[float, float, float], ...]:
    """Return distinct rounded Weyl coordinates in first-use order."""

    seen: dict[tuple[float, float, float], None] = {}
    for gate in gates:
        rounded = tuple(round(value, precision) for value in gate.coordinate.as_tuple())
        # Avoid presenting -0.0 as a distinct calibration target.
        cleaned = tuple(0.0 if value == 0 else value for value in rounded)
        key = (cleaned[0], cleaned[1], cleaned[2])
        seen.setdefault(key, None)
    return tuple(seen)


def mirror_near_identity_gates(
    gates: Sequence[CanonicalGate],
    *,
    threshold: float,
) -> tuple[tuple[CanonicalGate, ...], tuple[int, ...]]:
    """Mirror near-identity gates and report their indices.

    Each returned mirrored gate carries metadata stating that a logical SWAP
    must be absorbed by mapping bookkeeping.  The mapping update itself is
    the routing layer's responsibility.
    """

    if threshold < 0:
        raise ValueError("threshold must be nonnegative")
    transformed: list[CanonicalGate] = []
    mirrored_indices: list[int] = []
    for index, gate in enumerate(gates):
        if gate.coordinate.is_near_identity(threshold):
            metadata = dict(gate.metadata)
            metadata["original_coordinate"] = gate.coordinate.as_tuple()
            metadata["logical_swap_absorption_required"] = True
            transformed.append(
                CanonicalGate(
                    name=f"{gate.name}.mirrored",
                    qubits=gate.qubits,
                    coordinate=mirror_weyl_coordinate(gate.coordinate),
                    metadata=metadata,
                )
            )
            mirrored_indices.append(index)
        else:
            transformed.append(gate)
    return tuple(transformed), tuple(mirrored_indices)
