# Invaris Quantum ReQISC

Invaris Quantum ReQISC is an open-source research-software workbench for building, testing, and benchmarking reconfigurable quantum instruction-set components across hardware-aware compiler and control workflows.

http://qisc.invarisquantum.com
http://invarisquantum.com

## What this project is

This repository is an early-stage research-software workbench. It implements tested mathematical, gate-scheme, and compiler-analysis components for reconfigurable quantum instruction-set workflows. It does not yet provide a production compiler, calibrated hardware backend, or validated performance claims.

The project focuses on the implementation layer around reconfigurable quantum instruction-set components: canonical SU(4) representations, optimal-time gate-scheme planning, compiler analysis, routing, benchmark manifests, and reproducibility conventions. It is designed to let contributors add carefully reviewed algorithms without forcing heavyweight quantum SDK dependencies into the core package.

The research basis is Yang et al., *Reconfigurable Quantum Instruction Set Computers for High Performance Attainable on Hardware* ([arXiv:2511.06746](https://arxiv.org/abs/2511.06746)). See [docs/references.md](docs/references.md) for the citation and for the boundary between implemented components and planned work.

## Why this project exists

Quantum compiler research often crosses several boundaries at once: abstract two-qubit operation representation, hardware coupling structure, calibration assumptions, route selection, synthesis templates, and benchmark evidence. Those layers are frequently discussed together but implemented in ways that make it difficult to separate mathematical claims from engineering scaffolds and measured results.

Invaris Quantum ReQISC exists to make that separation explicit. The repository distinguishes between:

- mathematical primitives that can be validated locally;
- compiler transformations and analyses with explicit scope limits;
- benchmark records that separate manifests from claims;
- documentation and governance that keep scope, evidence, and contribution review visible.

## Current implementation status

The current version is a tested research-software core, not a completed quantum compiler. It includes:

- Weyl-chamber validation and canonicalization;
- canonical SU(4) gate matrices, Weyl-coordinate extraction, and full KAK decomposition with SU(2) local-factor recovery;
- exact gate mirroring for near-identity coordinates, with logical-SWAP absorption metadata;
- coupling-Hamiltonian normal forms, general coupling-tensor canonicalization, and optimal-time gate-scheme planning across the no-detuning and equal-amplitude execution modes;
- device-frame drive vectors and surrounding local corrections for general two-qubit Hamiltonians with static local fields;
- simulation and reconstruction checks for canonical-frame and device-frame gate plans;
- same-pair SU(4) fusion, three-qubit partitioning, compactness scoring, and resource-bound accounting;
- repeated three-qubit pattern extraction for template-synthesis accounting;
- SU(4)-aware mirroring-SABRE routing with decay, extended-set lookahead, last-mapped SWAP absorption, explicit non-absorbed SWAP emission, degree-based initial mapping, and bidirectional refinement;
- circuit-derived count, depth, distinct-coordinate, and model-duration metrics;
- deterministic benchmark harness, manifest loading, runnable examples, documentation, governance files, issue templates, CI workflows, and a Netlify-ready website layer.

## What is currently implemented

The package currently implements small, testable components:

```python
from invaris_reqisc.gates import SU4GateRecord, WeylCoordinate
from invaris_reqisc.gates.mirroring import mirrored_gate_record

coord = WeylCoordinate(0.01, 0.0, 0.0)
gate = SU4GateRecord("small-entangler", coord, metadata={"source": "example"})
mirrored = mirrored_gate_record(gate, threshold=0.05)

print(mirrored.as_dict())
```

Solve an optimal-time gate scheme under XY coupling:

```python
import math

from invaris_reqisc.gates import WeylCoordinate
from invaris_reqisc.hardware import CouplingHamiltonian, solve_gate_scheme

plan = solve_gate_scheme(
    WeylCoordinate(math.pi / 4, 0.0, 0.0),
    CouplingHamiltonian.xy(1.0),
)
print(plan.subscheme, plan.duration, plan.drive_amplitudes)
```

The compiler pipeline applies template analysis, hierarchical fusion and partitioning, and routing to a canonical-gate circuit:

```python
import math

from invaris_reqisc.compiler import (
    CanonicalGate,
    HierarchicalSynthesisPass,
    Pipeline,
    ProgramAwareTemplatePass,
    SU4AwareRoutingPass,
    Topology,
)
from invaris_reqisc.gates import WeylCoordinate

coord = WeylCoordinate(math.pi / 4, 0.0, 0.0)
gates = (
    CanonicalGate("first", (1, 2), coord),
    CanonicalGate("second", (0, 2), coord),
)
pipeline = Pipeline([
    ProgramAwareTemplatePass(),
    HierarchicalSynthesisPass(),
    SU4AwareRoutingPass(),
])
result = pipeline.run({"gates": gates, "topology": Topology([(0, 1), (1, 2)])})
print(result.final_state["routing_result"]["absorbed_swap_count"])
```

## What remains planned

The following areas are not represented as complete:

- numerical approximate synthesis of three-qubit blocks;
- device-specific pulse calibration, constrained drive axes, and hardware-control execution;
- optimal routing guarantees and validated comparisons with production SABRE implementations;
- validated comparisons against established compilers;
- backend adapters for Qiskit, BQSKit, TKET, Braket, CUDA-Q, or vendor systems;
- experimental benchmark claims.

Those areas are documented as extension paths and should be added only with tests, references, and clear evidence boundaries.

## Installation

Create a virtual environment, then install the package in editable mode:

```bash
python -m pip install -e ".[dev]"
```

The core package uses the Python standard library. Development tools are optional and installed through the `dev` extra.

## Quick start

Run the test suite:

```bash
pytest
```

Run lint and type checks:

```bash
ruff check .
mypy src
```

Run the examples:

```bash
python examples/minimal_hardware_profile.py
python examples/su4_gate_record.py
python examples/gate_mirroring_demo.py
python examples/compiler_pipeline_demo.py
python examples/benchmark_stub.py
python examples/gate_scheme_demo.py
python examples/kak_decomposition_demo.py
python examples/device_frame_demo.py
python examples/benchmark_harness_demo.py
```

## Repository structure

```text
src/invaris_reqisc/       Python package
  gates/                  SU(4), Weyl-coordinate, canonical, and mirroring primitives
  hardware/               Coupling Hamiltonian and hardware profile abstractions
  compiler/               Circuit records, passes, synthesis analysis, templates, and routing
  benchmarks/             Deterministic harness, manifest loading, metrics, and reports
  io/                     OpenQASM and JSON-schema placeholders
  validation/             Numerical and invariant validation helpers
examples/                 Runnable examples for implemented components
benchmarks/               Example benchmark and hardware-profile manifests
docs/                     Project documentation and contributor guides
.github/                  Issue templates, PR template, CI, lint, docs, and release dry-run workflows
website/                  Static public website/documentation home for Netlify
```

## Architecture overview

The repository is separated into four layers:

1. **Mathematical primitives.** Weyl coordinates, canonical matrices, coordinate extraction, mirroring, and validation rules.
2. **Gate-scheme and compiler layer.** Optimal-time control planning, circuit fusion and partitioning, template accounting, and SU(4)-aware routing.
3. **Benchmark and evidence layer.** Metrics, manifests, reproducibility fields, report records, and examples that avoid fabricated results.
4. **Governance/documentation layer.** Contribution processes, review rules, project scope, conduct, security reporting, and roadmap management.

## Example usage

Create a hardware profile:

```python
from invaris_reqisc.hardware import CouplingHamiltonian, HardwareProfile

profile = HardwareProfile(
    name="xy-example",
    coupling=CouplingHamiltonian(xx=1.0, yy=1.0, zz=0.0),
    native_1q_controls=("rx", "rz"),
    notes="Example XY-like coupling profile for documentation and tests.",
)

print(profile.summary())
```

Compare metric records:

```python
from invaris_reqisc.benchmarks import BenchmarkMetrics, compare_metrics

baseline = BenchmarkMetrics(10, 5, 120.0, 4)
candidate = BenchmarkMetrics(8, 4, 105.0, 3)
print(compare_metrics(baseline, candidate))
```

## Benchmark philosophy

Benchmark manifests are schema examples, and harness results are deterministic software-model comparisons, not hardware performance evidence. Any future benchmark report must identify the input program, hardware profile, pass configuration, software version, random seeds if applicable, execution environment, and whether results are simulated, analytical, or experimentally calibrated.

No performance claim should be merged unless the supporting data and method are reproducible from repository artifacts or explicitly labeled as external evidence.

## Contribution paths

Contributors can help by:

- adding validation tests for mathematical primitives;
- improving hardware-profile schema examples;
- proposing compiler-pass interfaces before implementing algorithms;
- adding benchmark manifests without inventing results;
- improving documentation and terminology;
- adding optional integration adapters behind extras.

Start with [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/contributor-onboarding.md](docs/contributor-onboarding.md).

## Roadmap summary

The roadmap proceeds from repository foundation to mathematical primitives, hardware profiles, compiler-pass interfaces, benchmark scaffolding, optional ecosystem integrations, reproducibility hardening, and research-extension work. See [ROADMAP.md](ROADMAP.md).

## Governance and conduct

The project uses documented maintainer responsibilities, proposal review, research-integrity checks, and conflict-resolution processes. See [GOVERNANCE.md](GOVERNANCE.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Citation

Use [CITATION.cff](CITATION.cff) to cite the project software. Cite Yang et al. separately for the underlying ReQISC research; see [docs/references.md](docs/references.md). Do not cite this repository as a substitute for citing external research papers, datasets, or tools used in downstream work.

## License

This project is licensed under the Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

## Third-party marks and affiliations

Third-party names, SDKs, compilers, cloud systems, hardware systems, and research platforms mentioned in this repository are descriptive references only. No sponsorship, endorsement, partnership, or affiliation is implied. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
