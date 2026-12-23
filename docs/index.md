# Invaris Quantum ReQISC Documentation

Invaris Quantum ReQISC is an research-software workbench for reconfigurable quantum instruction-set components.

## Repository map

- `src/invaris_reqisc/gates/`: Weyl coordinates, canonical matrices, coordinate extraction, and mirroring.
- `src/invaris_reqisc/hardware/`: coupling Hamiltonians, hardware profiles, and optimal-time gate-scheme planning.
- `src/invaris_reqisc/compiler/`: circuit records, template analysis, hierarchical analysis, routing, and the sequential pipeline.
- `src/invaris_reqisc/benchmarks/`: metric records, manifest loading, and report structures.
- `examples/`: runnable examples for implemented components.
- `benchmarks/`: manifest and hardware-profile examples.

## How to start

Install with `python -m pip install -e ".[dev]"`, run `pytest`, and read `docs/contributor-onboarding.md` before opening a larger proposal.

## Research basis

See [references.md](references.md) for the primary paper citation and the implementation map.
