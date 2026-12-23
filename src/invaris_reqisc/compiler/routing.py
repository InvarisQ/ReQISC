"""SU(4)-aware qubit routing with SWAP absorption.

The router maintains a front layer of dependency-ready gates, restricts
candidate SWAPs to edges incident to that layer, and scores them by front-
and extended-layer topological distance with SABRE-style decay penalties for
repeatedly swapped physical qubits.  A SWAP that can be absorbed into the
last mapped gate on the same physical pair changes that gate's Weyl
coordinate by the gate-mirroring transformation instead of adding a separate
two-qubit operation; non-absorbed SWAPs are emitted explicitly in the routed
gate sequence.  Bidirectional refinement alternates forward and reverse
routing passes to improve the initial mapping.

This remains a deterministic heuristic router.  It does not claim optimal
routing or reproduce every implementation detail of any particular SABRE
codebase.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from invaris_reqisc.compiler.circuit import CanonicalGate
from invaris_reqisc.gates.mirroring import mirror_weyl_coordinate
from invaris_reqisc.gates.weyl import WeylCoordinate


@dataclass(frozen=True)
class RoutingPlan:
    """Description of an SU(4)-aware routing strategy."""

    name: str
    coupling_constraints: tuple[str, ...]
    implemented: bool = False


@dataclass(frozen=True)
class RoutingConfig:
    """Heuristic parameters for mirroring-SABRE routing."""

    lookahead_weight: float = 0.5
    extended_set_size: int = 20
    decay_rate: float = 0.001
    decay_reset_interval: int = 50
    absorption_bonus: float = 0.25

    def __post_init__(self) -> None:
        if self.lookahead_weight < 0:
            raise ValueError("lookahead_weight must be nonnegative")
        if self.extended_set_size < 0:
            raise ValueError("extended_set_size must be nonnegative")
        if self.decay_rate < 0:
            raise ValueError("decay_rate must be nonnegative")
        if self.decay_reset_interval <= 0:
            raise ValueError("decay_reset_interval must be positive")
        if self.absorption_bonus < 0:
            raise ValueError("absorption_bonus must be nonnegative")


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
    extended_set_size: int = 20,
) -> float:
    if not front_indices:
        return 0.0
    front_cost = sum(
        topology.distance(mapping[gates[index].qubits[0]], mapping[gates[index].qubits[1]])
        for index in front_indices
    ) / len(front_indices)
    front_set = set(front_indices)
    front_qubits = {qubit for index in front_indices for qubit in gates[index].qubits}
    following_candidates = [gate for index, gate in enumerate(gates) if index not in front_set]
    # Extended-set gates that depend on the front layer are considered first;
    # remaining gates fill the set in program order.
    following_candidates.sort(key=lambda gate: gate.pair.isdisjoint(front_qubits))
    following = following_candidates[:extended_set_size]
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
    lookahead_weight: float | None = None,
    max_swaps: int = 1000,
    config: RoutingConfig | None = None,
) -> RoutingResult:
    """Route *gates* onto *topology* with greedy mirroring-SABRE scoring.

    ``initial_mapping`` maps logical to physical qubits.  Logical qubits not
    present in the mapping are assigned the remaining physical qubits in
    sorted order.  Executed gates in the result use physical qubit indices.
    """

    routing_config = config or RoutingConfig()
    if lookahead_weight is not None:
        routing_config = replace(routing_config, lookahead_weight=lookahead_weight)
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
    decay = {qubit: 1.0 for qubit in topology.qubits}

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
            lookahead_weight=routing_config.lookahead_weight,
            extended_set_size=routing_config.extended_set_size,
        )
        inverse_mapping = {physical: logical for logical, physical in mapping.items()}
        front_physical = {
            mapping[qubit] for index in front_indices for qubit in remaining[index].qubits
        }
        candidate_edges = [
            edge
            for edge in topology.edges
            if edge[0] in inverse_mapping
            and edge[1] in inverse_mapping
            and (edge[0] in front_physical or edge[1] in front_physical)
        ]
        if not candidate_edges:
            candidate_edges = [
                edge
                for edge in topology.edges
                if edge[0] in inverse_mapping and edge[1] in inverse_mapping
            ]
        candidates: list[tuple[float, tuple[int, int], dict[int, int], int | None]] = []
        for edge in candidate_edges:
            candidate_mapping = dict(mapping)
            left_logical = inverse_mapping[edge[0]]
            right_logical = inverse_mapping[edge[1]]
            candidate_mapping[left_logical], candidate_mapping[right_logical] = edge[1], edge[0]
            cost = _heuristic_cost(
                remaining,
                front_indices,
                candidate_mapping,
                topology,
                lookahead_weight=routing_config.lookahead_weight,
                extended_set_size=routing_config.extended_set_size,
            )
            absorbed_index = _last_mapped_gate_index(executed, edge)
            absorbable = absorbed_index is not None and cost < current_cost
            score = max(decay[edge[0]], decay[edge[1]]) * cost
            if absorbable:
                score -= routing_config.absorption_bonus
            candidates.append(
                (
                    score,
                    edge,
                    candidate_mapping,
                    absorbed_index if absorbable else None,
                )
            )
        if not candidates:
            raise ArithmeticError("no routable SWAP candidate is available")
        _, edge, mapping, absorbed_index = min(candidates, key=lambda item: (item[0], item[1]))
        decay[edge[0]] += routing_config.decay_rate
        decay[edge[1]] += routing_config.decay_rate
        if (len(inserted_swaps) + 1) % routing_config.decay_reset_interval == 0:
            decay = {qubit: 1.0 for qubit in topology.qubits}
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
        else:
            executed.append(
                CanonicalGate(
                    name="swap",
                    qubits=edge,
                    coordinate=WeylCoordinate(
                        0.7853981633974483,
                        0.7853981633974483,
                        0.7853981633974483,
                    ),
                    metadata={"inserted_swap": True},
                )
            )

    return RoutingResult(
        gates=tuple(executed),
        initial_mapping=initial,
        final_mapping=dict(mapping),
        inserted_swaps=tuple(inserted_swaps),
        absorbed_swap_count=absorbed,
    )


def degree_based_initial_mapping(
    gates: Sequence[CanonicalGate],
    topology: Topology,
) -> dict[int, int]:
    """Assign logical qubits to physical qubits by interaction degree.

    The most-connected logical qubit is placed on the most-connected physical
    qubit.  Remaining logical qubits are placed greedily next to their
    already-placed interaction partners when possible, preferring physical
    qubits with larger degree.  The result is deterministic and is intended
    as one candidate start for bidirectional refinement, not as an optimal
    mapping claim.
    """

    logical_qubits = sorted({qubit for gate in gates for qubit in gate.qubits})
    if len(logical_qubits) > len(topology.qubits):
        raise ValueError("topology has fewer physical qubits than the circuit requires")
    interaction_weight: dict[tuple[int, int], int] = {}
    logical_degree = {qubit: 0 for qubit in logical_qubits}
    for gate in gates:
        left, right = gate.qubits
        key = (min(left, right), max(left, right))
        interaction_weight[key] = interaction_weight.get(key, 0) + 1
        logical_degree[left] += 1
        logical_degree[right] += 1
    physical_degree = {qubit: len(topology.neighbors(qubit)) for qubit in topology.qubits}

    mapping: dict[int, int] = {}
    remaining_logical = set(logical_qubits)
    remaining_physical = set(topology.qubits)
    while remaining_logical:
        logical = max(
            remaining_logical,
            key=lambda qubit: (
                sum(
                    interaction_weight.get((min(qubit, placed), max(qubit, placed)), 0)
                    for placed in mapping
                ),
                logical_degree[qubit],
                -qubit,
            ),
        )

        def physical_score(physical: int, logical: int = logical) -> tuple[float, int, int]:
            adjacency_reward = 0.0
            for placed_logical, placed_physical in mapping.items():
                weight = interaction_weight.get(
                    (min(logical, placed_logical), max(logical, placed_logical)), 0
                )
                if weight:
                    adjacency_reward += weight / topology.distance(physical, placed_physical)
            return (adjacency_reward, physical_degree[physical], -physical)

        physical = max(remaining_physical, key=physical_score)
        mapping[logical] = physical
        remaining_logical.remove(logical)
        remaining_physical.remove(physical)
    return mapping


def bidirectional_mirroring_sabre_route(
    gates: Sequence[CanonicalGate],
    topology: Topology,
    *,
    initial_mapping: Mapping[int, int] | None = None,
    iterations: int = 3,
    max_swaps: int = 1000,
    config: RoutingConfig | None = None,
    try_degree_mapping: bool = True,
) -> RoutingResult:
    """Route with forward/reverse initial-mapping refinement.

    Each refinement round routes the circuit forward, routes the reversed
    circuit from the resulting final mapping, and uses the reverse pass final
    mapping as the next forward initial mapping.  The best forward result by
    non-absorbed SWAP overhead, then total inserted SWAPs, is returned.
    """

    if iterations <= 0:
        raise ValueError("iterations must be positive")
    starts: list[Mapping[int, int] | None] = [initial_mapping]
    if try_degree_mapping and gates:
        degree_mapping = degree_based_initial_mapping(gates, topology)
        if initial_mapping is None or dict(initial_mapping) != degree_mapping:
            starts.append(degree_mapping)

    best: RoutingResult | None = None
    reversed_gates = tuple(reversed(gates))
    for start in starts:
        mapping: Mapping[int, int] | None = start
        for _ in range(iterations):
            forward = mirroring_sabre_route(
                gates,
                topology,
                initial_mapping=mapping,
                max_swaps=max_swaps,
                config=config,
            )
            if best is None or (forward.swap_overhead, len(forward.inserted_swaps)) < (
                best.swap_overhead,
                len(best.inserted_swaps),
            ):
                best = forward
            reverse = mirroring_sabre_route(
                reversed_gates,
                topology,
                initial_mapping=forward.final_mapping,
                max_swaps=max_swaps,
                config=config,
            )
            if reverse.final_mapping == forward.initial_mapping:
                break
            mapping = reverse.final_mapping
    if best is None:  # pragma: no cover - starts is never empty
        raise ArithmeticError("bidirectional routing produced no result")
    return best
