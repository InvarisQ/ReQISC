import math

import pytest

from invaris_reqisc.benchmarks import metrics_from_circuit
from invaris_reqisc.compiler import (
    CanonicalGate,
    HierarchicalSynthesisPass,
    Pipeline,
    ProgramAwareTemplatePass,
    RoutingConfig,
    SU4AwareRoutingPass,
    Topology,
    analyze_hierarchical_synthesis,
    analyze_three_qubit_templates,
    bidirectional_mirroring_sabre_route,
    cnot_lower_bound,
    degree_based_initial_mapping,
    fuse_adjacent_same_pair,
    mirroring_sabre_route,
    su4_lower_bound,
)
from invaris_reqisc.gates import WeylCoordinate
from invaris_reqisc.hardware import CouplingHamiltonian

CNOT_COORD = WeylCoordinate(math.pi / 4, 0.0, 0.0)


def gate(name: str, qubits: tuple[int, int], coord: WeylCoordinate = CNOT_COORD) -> CanonicalGate:
    return CanonicalGate(name=name, qubits=qubits, coordinate=coord)


def test_same_pair_fusion_uses_matrix_product() -> None:
    gates = (
        gate("a", (0, 1), WeylCoordinate(0.2, 0.1, 0.0)),
        gate("b", (1, 0), WeylCoordinate(0.2, 0.1, 0.0)),
        gate("c", (1, 2)),
    )
    fused = fuse_adjacent_same_pair(gates)
    assert len(fused) == 2
    assert fused[0].coordinate.almost_equal(WeylCoordinate(0.4, 0.2, 0.0), tolerance=1e-9)


def test_resource_lower_bounds() -> None:
    assert su4_lower_bound(3) == 6
    assert cnot_lower_bound(3) == 14
    assert su4_lower_bound(2) == 1


def test_hierarchical_analysis_partitions_and_scores() -> None:
    gates = tuple(gate(f"g{index}", (index % 2, index % 2 + 1)) for index in range(6))
    analysis = analyze_hierarchical_synthesis(gates)
    assert analysis.original_gate_count == 6
    assert analysis.blocks
    assert 0.0 <= analysis.compactness <= 1.0
    assert analysis.as_dict()["su4_lower_bound_3q"] == 6


def test_template_analysis_counts_reused_patterns() -> None:
    pattern = (gate("cx", (0, 1)), gate("cx", (1, 2)), gate("cx", (0, 1)))
    shifted = (gate("cx", (3, 4)), gate("cx", (4, 5)), gate("cx", (3, 4)))
    analysis = analyze_three_qubit_templates(pattern + shifted)
    assert analysis.total_blocks == 2
    assert analysis.distinct_pattern_count == 1
    assert analysis.patterns[0].occurrences == 2
    assert analysis.reuse_factor == pytest.approx(2.0)


def test_routing_absorbs_swap_into_last_mapped_gate() -> None:
    gates = (gate("first", (1, 2)), gate("second", (0, 2)))
    result = mirroring_sabre_route(gates, Topology([(0, 1), (1, 2)]))
    assert result.inserted_swaps == ((1, 2),)
    assert result.absorbed_swap_count == 1
    assert result.swap_overhead == 0
    assert result.gates[0].name.endswith("swap-absorbed")
    assert result.final_mapping[2] == 1


def test_routing_rejects_disconnected_topology() -> None:
    with pytest.raises(ValueError, match="disconnected"):
        mirroring_sabre_route(
            (gate("a", (0, 2)),),
            Topology([(0, 1), (2, 3)]),
            initial_mapping={0: 0, 2: 2},
        )


def test_pipeline_runs_real_passes() -> None:
    gates = (gate("a", (1, 2)), gate("b", (0, 2)))
    pipeline = Pipeline(
        [ProgramAwareTemplatePass(), HierarchicalSynthesisPass(), SU4AwareRoutingPass()]
    )
    result = pipeline.run({"gates": gates, "topology": Topology([(0, 1), (1, 2)])})
    assert result.final_state["template_analysis"]["distinct_pattern_count"] >= 1
    assert result.final_state["hierarchical_synthesis_analysis"]["original_gate_count"] == 2
    assert result.final_state["routing_result"]["absorbed_swap_count"] == 1


def test_metrics_from_circuit_uses_model_duration() -> None:
    gates = (gate("a", (0, 1)), gate("b", (1, 2)))
    metrics = metrics_from_circuit(gates, CouplingHamiltonian.xy(1.0))
    assert metrics.two_qubit_gate_count == 2
    assert metrics.depth_2q == 2
    assert metrics.distinct_su4_count == 1
    assert metrics.pulse_duration_estimate == pytest.approx(math.pi)


def test_routing_emits_nonabsorbed_swaps() -> None:
    gates = (gate("far", (0, 3)),)
    result = mirroring_sabre_route(gates, Topology([(0, 1), (1, 2), (2, 3)]))
    assert result.swap_overhead == len(result.inserted_swaps)
    assert sum(1 for item in result.gates if item.name == "swap") == result.swap_overhead
    assert result.gates[-1].name == "far"


def test_bidirectional_routing_not_worse_than_greedy_on_seeded_case() -> None:
    import random

    generator = random.Random(3)
    gates = tuple(gate(f"g{index}", tuple(generator.sample(range(8), 2))) for index in range(60))
    topology = Topology([(qubit, qubit + 1) for qubit in range(7)])
    greedy = mirroring_sabre_route(gates, topology)
    bidirectional = bidirectional_mirroring_sabre_route(
        gates, topology, iterations=4, config=RoutingConfig(decay_rate=0.001)
    )
    assert bidirectional.swap_overhead <= greedy.swap_overhead


def test_degree_based_initial_mapping_is_bijection() -> None:
    gates = (gate("a", (0, 1)), gate("b", (0, 2)), gate("c", (0, 3)))
    mapping = degree_based_initial_mapping(gates, Topology([(0, 1), (1, 2), (2, 3)]))
    assert set(mapping) == {0, 1, 2, 3}
    assert len(set(mapping.values())) == 4
