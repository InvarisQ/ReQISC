"""SU(4)-aware qubit routing with SWAP absorption.

The router follows the mirroring-SABRE idea at a deliberately bounded scope:
it maintains a front layer of dependency-ready gates, scores candidate SWAPs
by the topological distance of the front and following layers, and prefers a
SWAP that can be absorbed into the last mapped gate on the same physical
pair.  Absorption changes that gate's Weyl coordinate by the gate-mirroring
transformation instead of adding a separate two-qubit operation.

This is a deterministic greedy router, not a reproduction of the full SABRE
lookahead, decay, and bidirectional-search machinery.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from invaris_reqisc.compiler.circuit import CanonicalGate
from invaris_reqisc.gates.mirroring import mirror_weyl_coordinate


@dataclass(frozen=True)
class RoutingPlan:
    """Description of an SU(4)-aware routing strategy."""

    name: str
    coupling_constraints: tuple[str, ...]
    implemented: bool = False


@dataclass(frozen=True)
class Topology:
    """Undirected physical coupling graph."""

    edges: tuple[tuple[int, int], ...]

    def __init__(self, edges: Iterable[tuple[int, int]]) -> None:
        normalized: set[tuple[int, int]] = set()
        for left, right in edges:
            if left == right:
                raise ValueError("topology edges must connect distinct qubits")
            if left < 0 or right < 0:
                raise ValueError("topology qubit indices must be nonnegative")
            normalized.add((min(left, right), max(left, right)))
        if not normalized:
            raise ValueError("topology must contain at least one edge")
        object.__setattr__(self, "edges", tuple(sorted(normalized)))

    @property
    def qubits(self) -> tuple[int, ...]:
        """Return sorted physical qubit indices present in the graph."""

        return tuple(sorted({qubit for edge in self.edges for qubit in edge}))

    def neighbors(self, qubit: int) -> tuple[int, ...]:
        """Return physical neighbors of *qubit*."""

        result: list[int] = []
        for left, right in self.edges:
            if left == qubit:
                result.append(right)
            elif right == qubit:
                result.append(left)
        return tuple(sorted(result))

    def is_adjacent(self, left: int, right: int) -> bool:
        """Return whether two physical qubits are directly coupled."""

        return (min(left, right), max(left, right)) in self.edges

    def distance(self, start: int, goal: int) -> int:
        """Return shortest-path distance, raising if the graph disconnects them."""

        if start == goal:
            return 0
        visited = {start}
        queue: deque[tuple[int, int]] = deque([(start, 0)])
        while queue:
            qubit, distance = queue.popleft()
            for neighbor in self.neighbors(qubit):
                if neighbor == goal:
                    return distance + 1
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, distance + 1))
        raise ValueError(f"physical qubits {start} and {goal} are disconnected")


@dataclass(frozen=True)
class RoutingResult:
    """Result of routing a canonical-gate circuit onto a topology."""

    gates: tuple[CanonicalGate, ...]
    initial_mapping: dict[int, int]
    final_mapping: dict[int, int]
    inserted_swaps: tuple[tuple[int, int], ...]
    absorbed_swap_count: int

    @property
    def swap_overhead(self) -> int:
        """Return SWAPs that remain as additional two-qubit operations."""

        return len(self.inserted_swaps) - self.absorbed_swap_count

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable routing record."""

        return {
            "gates": [gate.as_dict() for gate in self.gates],
            "initial_mapping": dict(self.initial_mapping),
            "final_mapping": dict(self.final_mapping),
            "inserted_swaps": self.inserted_swaps,
            "absorbed_swap_count": self.absorbed_swap_count,
            "swap_overhead": self.swap_overhead,
        }


def _front_layer_indices(gates: Sequence[CanonicalGate]) -> list[int]:
    seen_qubits: set[int] = set()
    front: list[int] = []
    for index, gate in enumerate(gates):
        if seen_qubits.isdisjoint(gate.qubits):
            front.append(index)
        seen_qubits.update(gate.qubits)
    return front


def _heuristic_cost(
    gates: Sequence[CanonicalGate],
    front_indices: Sequence[int],
    mapping: Mapping[int, int],
    topology: Topology,
    *,
    lookahead_weight: float,
) -> float:
    if not front_indices:
        return 0.0
    front_cost = sum(
        topology.distance(mapping[gates[index].qubits[0]], mapping[gates[index].qubits[1]])
        for index in front_indices
    ) / len(front_indices)
    front_set = set(front_indices)
    following = [gate for index, gate in enumerate(gates) if index not in front_set][:20]
    if not following:
        return front_cost
    following_cost = sum(
        topology.distance(mapping[gate.qubits[0]], mapping[gate.qubits[1]]) for gate in following
    ) / len(following)
    return front_cost + lookahead_weight * following_cost


def _last_mapped_gate_index(
    executed: Sequence[CanonicalGate], physical_pair: tuple[int, int]
) -> int | None:
    pair = frozenset(physical_pair)
    for index in range(len(executed) - 1, -1, -1):
        gate = executed[index]
        if gate.pair == pair:
            return index
        if not gate.pair.isdisjoint(pair):
            return None
    return None


def mirroring_sabre_route(
    gates: Sequence[CanonicalGate],
    topology: Topology,
    *,
    initial_mapping: Mapping[int, int] | None = None,
    lookahead_weight: float = 0.5,
    max_swaps: int = 1000,
) -> RoutingResult:
    """Route *gates* onto *topology* with greedy mirroring-SABRE scoring.

    ``initial_mapping`` maps logical to physical qubits.  Logical qubits not
    present in the mapping are assigned the remaining physical qubits in
    sorted order.  Executed gates in the result use physical qubit indices.
    """

    if lookahead_weight < 0:
        raise ValueError("lookahead_weight must be nonnegative")
    if max_swaps < 0:
        raise ValueError("max_swaps must be nonnegative")
    logical_qubits = sorted({qubit for gate in gates for qubit in gate.qubits})
    mapping: dict[int, int] = dict(initial_mapping or {})
    if len(set(mapping.values())) != len(mapping):
        raise ValueError("initial_mapping must assign distinct physical qubits")
    unknown_physical = set(mapping.values()) - set(topology.qubits)
    if unknown_physical:
        raise ValueError(
            f"initial_mapping uses qubits outside the topology: {sorted(unknown_physical)}"
        )
    remaining_physical = [qubit for qubit in topology.qubits if qubit not in mapping.values()]
    for logical in logical_qubits:
        if logical not in mapping:
            if not remaining_physical:
                raise ValueError("topology has fewer physical qubits than the circuit requires")
            mapping[logical] = remaining_physical.pop(0)
    initial = dict(mapping)

    remaining = list(gates)
    executed: list[CanonicalGate] = []
    inserted_swaps: list[tuple[int, int]] = []
    absorbed = 0

    while remaining:
        front_indices = _front_layer_indices(remaining)
        executable = [
            index
            for index in front_indices
            if topology.is_adjacent(
                mapping[remaining[index].qubits[0]],
                mapping[remaining[index].qubits[1]],
            )
        ]
        if executable:
            gate = remaining.pop(executable[0])
            executed.append(
                replace(
                    gate,
                    qubits=(mapping[gate.qubits[0]], mapping[gate.qubits[1]]),
                )
            )
            continue
        if len(inserted_swaps) >= max_swaps:
            raise ArithmeticError("routing exceeded the maximum SWAP count")

        current_cost = _heuristic_cost(
            remaining,
            front_indices,
            mapping,
            topology,
            lookahead_weight=lookahead_weight,
        )
        inverse_mapping = {physical: logical for logical, physical in mapping.items()}
        candidates: list[tuple[int, float, tuple[int, int], dict[int, int], int | None]] = []
        for edge in topology.edges:
            if edge[0] not in inverse_mapping or edge[1] not in inverse_mapping:
                continue
            candidate_mapping = dict(mapping)
            left_logical = inverse_mapping[edge[0]]
            right_logical = inverse_mapping[edge[1]]
            candidate_mapping[left_logical], candidate_mapping[right_logical] = edge[1], edge[0]
            cost = _heuristic_cost(
                remaining,
                front_indices,
                candidate_mapping,
                topology,
                lookahead_weight=lookahead_weight,
            )
            absorbed_index = _last_mapped_gate_index(executed, edge)
            absorbable = absorbed_index is not None and cost < current_cost
            candidates.append(
                (
                    0 if absorbable else 1,
                    cost,
                    edge,
                    candidate_mapping,
                    absorbed_index if absorbable else None,
                )
            )
        if not candidates:
            raise ArithmeticError("no routable SWAP candidate is available")
        _, _, edge, mapping, absorbed_index = min(
            candidates, key=lambda item: (item[0], item[1], item[2])
        )
        inserted_swaps.append(edge)
        if absorbed_index is not None:
            previous = executed[absorbed_index]
            metadata = dict(previous.metadata)
            metadata["absorbed_swap"] = edge
            metadata["coordinate_before_swap_absorption"] = previous.coordinate.as_tuple()
            executed[absorbed_index] = replace(
                previous,
                name=f"{previous.name}.swap-absorbed",
                coordinate=mirror_weyl_coordinate(previous.coordinate),
                metadata=metadata,
            )
            absorbed += 1

    return RoutingResult(
        gates=tuple(executed),
        initial_mapping=initial,
        final_mapping=dict(mapping),
        inserted_swaps=tuple(inserted_swaps),
        absorbed_swap_count=absorbed,
    )
