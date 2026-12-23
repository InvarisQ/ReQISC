from invaris_reqisc.benchmarks import (
    BenchmarkCase,
    default_benchmark_cases,
    grid_topology,
    qft_like_circuit,
    random_pair_circuit,
    run_benchmark_case,
    run_benchmark_suite,
)
from invaris_reqisc.hardware import CouplingHamiltonian


def test_random_pair_circuit_is_deterministic() -> None:
    first = random_pair_circuit(6, 12, seed=42)
    second = random_pair_circuit(6, 12, seed=42)
    assert [(gate.qubits, gate.coordinate) for gate in first] == [
        (gate.qubits, gate.coordinate) for gate in second
    ]


def test_qft_like_circuit_pair_count() -> None:
    assert len(qft_like_circuit(5)) == 10


def test_benchmark_case_reports_routing_metrics() -> None:
    case = BenchmarkCase(
        name="small-grid",
        gates=random_pair_circuit(9, 24, seed=7),
        topology=grid_topology(3, 3),
        coupling=CouplingHamiltonian.xy(1.0),
        seed=7,
    )
    result = run_benchmark_case(case, bidirectional_iterations=2)
    assert result.logical_metrics.two_qubit_gate_count == 24
    assert result.bidirectional_swap_overhead <= result.greedy_swap_overhead
    assert result.as_dict()["name"] == "small-grid"


def test_default_benchmark_suite_shape() -> None:
    cases = default_benchmark_cases(seed=123)
    assert [case.name for case in cases] == [
        "random-pair-line-8",
        "random-pair-grid-4x4",
        "qft-like-line-8",
        "layered-ring-12",
    ]
    report = run_benchmark_suite(cases[:1], bidirectional_iterations=1)
    assert report["hardware_measurement"] is False
    assert report["aggregate"]["case_count"] == 1
