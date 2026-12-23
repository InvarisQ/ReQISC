import json

from invaris_reqisc.benchmarks import run_benchmark_suite

report = run_benchmark_suite(bidirectional_iterations=2)
print(json.dumps(report["aggregate"], indent=2, sort_keys=True))
for case in report["cases"]:
    print(
        case["name"],
        "greedy overhead",
        case["greedy_swap_overhead"],
        "bidirectional overhead",
        case["bidirectional_swap_overhead"],
    )
