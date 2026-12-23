"""Deterministic benchmark harness for compiler and routing comparisons.

The harness generates seeded canonical-gate circuits, routes them with the
greedy and bidirectional mirroring-SABRE routers, and records count, depth,
distinct-coordinate, template-reuse, and model-duration metrics.  Results are
software-model comparisons under the stated coupling and topology.  They are
not hardware measurements and do not reproduce any external benchmark suite.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from invaris_reqisc.benchmarks.metrics import BenchmarkMetrics, metrics_from_circuit
from invaris_reqisc.compiler.circuit import CanonicalGate
from invaris_reqisc.compiler.routing import (
    RoutingConfig,
    Topology,
    bidirectional_mirroring_sabre_route,
    mirroring_sabre_route,
)
from invaris_reqisc.compiler.synthesis import analyze_hierarchical_synthesis
from invaris_reqisc.compiler.templates import analyze_three_qubit_templates
from invaris_reqisc.gates.weyl import WeylCoordinate
from invaris_reqisc.hardware.hamiltonian import CouplingHamiltonian

_COORDINATE_PALETTE: tuple[WeylCoordinate, ...] = (
    WeylCoordinate(math.pi / 4, 0.0, 0.0),
    WeylCoordinate(math.pi / 4, math.pi / 8, 0.0),
    WeylCoordinate(math.pi / 8, math.pi / 8, 0.0),
    WeylCoordinate(0.6, 0.3, 0.1),
    WeylCoordinate(0.5, 0.25, -0.1),
    WeylCoordinate(0.2, 0.1, 0.0),
)


def line_topology(qubit_count: int) -> Topology:
    """Return a nearest-neighbor line topology."""

    if qubit_count < 2:
        raise ValueError("qubit_count must be at least 2")
    return Topology([(qubit, qubit + 1) for qubit in range(qubit_count - 1)])


def ring_topology(qubit_count: int) -> Topology:
    """Return a ring topology."""

    if qubit_count < 3:
        raise ValueError("qubit_count must be at least 3")
    return Topology([(qubit, (qubit + 1) % qubit_count) for qubit in range(qubit_count)])


def grid_topology(rows: int, columns: int) -> Topology:
    """Return a rectangular grid topology with row-major qubit indices."""

    if rows <= 0 or columns <= 0 or rows * columns < 2:
        raise ValueError("grid must contain at least two qubits")
    edges: list[tuple[int, int]] = []
    for row in range(rows):
        for column in range(columns):
            qubit = row * columns + column
            if column + 1 < columns:
                edges.append((qubit, qubit + 1))
            if row + 1 < rows:
                edges.append((qubit, qubit + columns))
    return Topology(edges)


def random_pair_circuit(
    qubit_count: int,
    gate_count: int,
    *,
    seed: int,
) -> tuple[CanonicalGate, ...]:
    """Generate a seeded random-pair canonical-gate circuit."""

    if qubit_count < 2:
        raise ValueError("qubit_count must be at least 2")
    if gate_count < 0:
        raise ValueError("gate_count must be nonnegative")
    generator = random.Random(seed)
    gates: list[CanonicalGate] = []
    for index in range(gate_count):
        left, right = generator.sample(range(qubit_count), 2)
        coordinate = _COORDINATE_PALETTE[generator.randrange(len(_COORDINATE_PALETTE))]
        gates.append(
            CanonicalGate(
                name=f"random-{index}",
                qubits=(left, right),
                coordinate=coordinate,
                metadata={"family": "random-pair", "seed": seed},
            )
        )
    return tuple(gates)


def qft_like_circuit(qubit_count: int) -> tuple[CanonicalGate, ...]:
    """Generate controlled-phase interaction pairs in a QFT-like pattern.

    A controlled phase ``diag(1, 1, 1, exp(i theta))`` is locally equivalent
    to ``Can(theta/4, 0, 0)``.  Single-qubit Hadamards and phase corrections
    are outside the canonical two-qubit circuit record, so the family is
    labeled QFT-like rather than presented as a complete QFT circuit.
    """

    if qubit_count < 2:
        raise ValueError("qubit_count must be at least 2")
    gates: list[CanonicalGate] = []
    for target in range(qubit_count):
        for control in range(target + 1, qubit_count):
            theta = math.pi / (2 ** (control - target - 1))
            gates.append(
                CanonicalGate(
                    name=f"controlled-phase-{control}-{target}",
                    qubits=(control, target),
                    coordinate=WeylCoordinate(theta / 4.0, 0.0, 0.0),
                    metadata={"family": "qft-like", "theta": theta},
                )
            )
    return tuple(gates)


def layered_circuit(
    qubit_count: int,
    layers: int,
    *,
    seed: int,
) -> tuple[CanonicalGate, ...]:
    """Generate seeded layers of disjoint random pair interactions."""

    if qubit_count < 2:
        raise ValueError("qubit_count must be at least 2")
    if layers < 0:
        raise ValueError("layers must be nonnegative")
    generator = random.Random(seed)
    gates: list[CanonicalGate] = []
    for layer in range(layers):
        order = list(range(qubit_count))
        generator.shuffle(order)
        for offset in range(0, qubit_count - 1, 2):
            coordinate = _COORDINATE_PALETTE[generator.randrange(len(_COORDINATE_PALETTE))]
            gates.append(
                CanonicalGate(
                    name=f"layer-{layer}-{offset // 2}",
                    qubits=(order[offset], order[offset + 1]),
                    coordinate=coordinate,
                    metadata={"family": "layered", "seed": seed, "layer": layer},
                )
            )
    return tuple(gates)


@dataclass(frozen=True)
class BenchmarkCase:
    """One deterministic routing/compiler benchmark case."""

    name: str
    gates: tuple[CanonicalGate, ...]
    topology: Topology
    coupling: CouplingHamiltonian
    seed: int | None = None


@dataclass(frozen=True)
class BenchmarkCaseResult:
    """Metrics and routing outcomes for one benchmark case."""

    name: str
    seed: int | None
    logical_metrics: BenchmarkMetrics
    greedy_metrics: BenchmarkMetrics
    bidirectional_metrics: BenchmarkMetrics
    greedy_inserted_swaps: int
    greedy_absorbed_swaps: int
    bidirectional_inserted_swaps: int
    bidirectional_absorbed_swaps: int
    template_distinct_patterns: int
    template_reuse_factor: float
    hierarchical_candidate_blocks: int

    @property
    def greedy_swap_overhead(self) -> int:
        """Return non-absorbed greedy SWAP count."""

        return self.greedy_inserted_swaps - self.greedy_absorbed_swaps

    @property
    def bidirectional_swap_overhead(self) -> int:
        """Return non-absorbed bidirectional SWAP count."""

        return self.bidirectional_inserted_swaps - self.bidirectional_absorbed_swaps

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable case result."""

        return {
            "name": self.name,
            "seed": self.seed,
            "logical_metrics": self.logical_metrics.as_dict(),
            "greedy_metrics": self.greedy_metrics.as_dict(),
            "bidirectional_metrics": self.bidirectional_metrics.as_dict(),
            "greedy_inserted_swaps": self.greedy_inserted_swaps,
            "greedy_absorbed_swaps": self.greedy_absorbed_swaps,
            "greedy_swap_overhead": self.greedy_swap_overhead,
            "bidirectional_inserted_swaps": self.bidirectional_inserted_swaps,
            "bidirectional_absorbed_swaps": self.bidirectional_absorbed_swaps,
            "bidirectional_swap_overhead": self.bidirectional_swap_overhead,
            "template_distinct_patterns": self.template_distinct_patterns,
            "template_reuse_factor": self.template_reuse_factor,
            "hierarchical_candidate_blocks": self.hierarchical_candidate_blocks,
        }


def run_benchmark_case(
    case: BenchmarkCase,
    *,
    routing_config: RoutingConfig | None = None,
    bidirectional_iterations: int = 3,
) -> BenchmarkCaseResult:
    """Run greedy and bidirectional routing for one benchmark case."""

    greedy = mirroring_sabre_route(case.gates, case.topology, config=routing_config)
    bidirectional = bidirectional_mirroring_sabre_route(
        case.gates,
        case.topology,
        iterations=bidirectional_iterations,
        config=routing_config,
    )
    templates = analyze_three_qubit_templates(case.gates)
    hierarchy = analyze_hierarchical_synthesis(case.gates)
    return BenchmarkCaseResult(
        name=case.name,
        seed=case.seed,
        logical_metrics=metrics_from_circuit(case.gates, case.coupling),
        greedy_metrics=metrics_from_circuit(greedy.gates, case.coupling),
        bidirectional_metrics=metrics_from_circuit(bidirectional.gates, case.coupling),
        greedy_inserted_swaps=len(greedy.inserted_swaps),
        greedy_absorbed_swaps=greedy.absorbed_swap_count,
        bidirectional_inserted_swaps=len(bidirectional.inserted_swaps),
        bidirectional_absorbed_swaps=bidirectional.absorbed_swap_count,
        template_distinct_patterns=templates.distinct_pattern_count,
        template_reuse_factor=templates.reuse_factor,
        hierarchical_candidate_blocks=len(hierarchy.synthesis_candidate_blocks),
    )


def default_benchmark_cases(*, seed: int = 20261223) -> tuple[BenchmarkCase, ...]:
    """Return the deterministic default benchmark suite."""

    coupling = CouplingHamiltonian.xy(1.0)
    return (
        BenchmarkCase(
            name="random-pair-line-8",
            gates=random_pair_circuit(8, 60, seed=seed),
            topology=line_topology(8),
            coupling=coupling,
            seed=seed,
        ),
        BenchmarkCase(
            name="random-pair-grid-4x4",
            gates=random_pair_circuit(16, 96, seed=seed + 1),
            topology=grid_topology(4, 4),
            coupling=coupling,
            seed=seed + 1,
        ),
        BenchmarkCase(
            name="qft-like-line-8",
            gates=qft_like_circuit(8),
            topology=line_topology(8),
            coupling=coupling,
        ),
        BenchmarkCase(
            name="layered-ring-12",
            gates=layered_circuit(12, 12, seed=seed + 2),
            topology=ring_topology(12),
            coupling=coupling,
            seed=seed + 2,
        ),
    )


def run_benchmark_suite(
    cases: Sequence[BenchmarkCase] | None = None,
    *,
    routing_config: RoutingConfig | None = None,
    bidirectional_iterations: int = 3,
) -> dict[str, Any]:
    """Run a benchmark suite and return a JSON-serializable report."""

    selected = tuple(cases) if cases is not None else default_benchmark_cases()
    results = [
        run_benchmark_case(
            case,
            routing_config=routing_config,
            bidirectional_iterations=bidirectional_iterations,
        )
        for case in selected
    ]
    count = len(results)
    aggregate = {
        "case_count": count,
        "mean_greedy_swap_overhead": (
            sum(result.greedy_swap_overhead for result in results) / count if count else 0.0
        ),
        "mean_bidirectional_swap_overhead": (
            sum(result.bidirectional_swap_overhead for result in results) / count if count else 0.0
        ),
        "mean_greedy_duration_estimate": (
            sum(result.greedy_metrics.pulse_duration_estimate for result in results) / count
            if count
            else 0.0
        ),
        "mean_bidirectional_duration_estimate": (
            sum(result.bidirectional_metrics.pulse_duration_estimate for result in results) / count
            if count
            else 0.0
        ),
    }
    return {
        "benchmark_kind": "deterministic software-model comparison",
        "hardware_measurement": False,
        "bidirectional_iterations": bidirectional_iterations,
        "aggregate": aggregate,
        "cases": [result.as_dict() for result in results],
    }
