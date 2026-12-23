# Changelog

All notable changes to this project will be documented in this file.

## 0.3.0 - 2026-12-23

### Added

- Full KAK decomposition with SU(2) local-factor recovery, global phase, and
  reconstruction checks, including degenerate Weyl-chamber boundaries.
- SU(2), quaternion, and SO(3) conversion helpers.
- General two-qubit Hamiltonian records with coupling tensors, static local
  fields, and identity coefficients.
- Coupling-tensor canonicalization into proper-rotation frames with
  `a >= b >= abs(c)` coefficients.
- Device-frame gate planning with rotated drive vectors, static-field
  subtraction, surrounding local corrections, and simulation checks.
- Routing configuration with decay penalties, extended-set lookahead, and
  absorption scoring.
- Degree-based initial mapping and bidirectional mirroring-SABRE refinement.
- Deterministic benchmark harness with seeded random-pair, QFT-like, and
  layered circuits over line, ring, and grid topologies.
- KAK, device-frame, and benchmark-harness examples.

### Changed

- Non-absorbed routing SWAPs are now emitted explicitly in the routed gate
  sequence.
- Candidate routing SWAPs are restricted to edges incident to the front layer
  when such candidates exist.

### Notes

- Numerical approximate synthesis, calibrated pulse execution, constrained
  drive axes, and experimental benchmark claims remain future work.

## 0.2.0 - 2026-12-23

### Added

- Weyl-chamber canonicalization and coordinate extraction from arbitrary
  two-qubit unitaries.
- Canonical SU(4) gate matrices and named gate coordinates.
- Exact near-identity gate mirroring with logical-SWAP absorption metadata.
- Coupling-Hamiltonian normal forms and optimal-time gate-scheme planning
  across no-detuning and equal-amplitude execution modes.
- Canonical-gate circuit records, same-pair fusion, three-qubit partitioning,
  compactness scoring, and resource-bound accounting.
- Repeated three-qubit pattern extraction for template-synthesis accounting.
- Greedy SU(4)-aware routing with last-mapped SWAP absorption.
- Circuit-derived metrics and a primary research reference page.

### Changed

- Compiler passes now perform their implemented analyses and transformations
  when supplied with a canonical-gate circuit, and report missing inputs
  explicitly.
- Repository and citation metadata now point to the public project location.

### Notes

- Local KAK factor recovery, numerical approximate synthesis, device
  calibration, and experimental benchmark claims remain future work.

## 0.1.0 - 2026-07-09

### Added

- Initial research-software repository foundation.
- Typed primitives for Weyl coordinates, SU(4) gate records, coupling Hamiltonians, and hardware profiles.
- Gate-mirroring scaffold for near-identity coordinates.
- Compiler-pass interface and pipeline scaffold.
- Benchmark metrics, manifest loading, and report records.
- Examples, tests, documentation, governance files, issue templates, CI workflows, and Netlify-ready website layer.

### Notes

- No benchmark performance claims are included.
- Full compiler, pulse-control, routing, calibration, and backend integration algorithms remain future work.
