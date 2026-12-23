# Architecture

## Layer 1: Mathematical primitives

Mathematical primitives include Weyl coordinates, canonical gate matrices, coordinate extraction, full KAK decomposition, SU(2)/SO(3) conversions, gate mirroring, coupling records, and finite-value validation.

## Layer 2: Compiler workflow

The compiler layer provides canonical-gate circuit records, template-pattern extraction, hierarchical fusion and partitioning analysis, mirroring-SABRE routing with decay and bidirectional refinement, and a sequential pipeline. Numerical approximate synthesis is not yet implemented.

## Layer 3: Hardware profiles

Hardware profiles capture coupling Hamiltonians and native one-qubit controls. The gate-scheme solver plans optimal-time execution in the canonical coupling frame and lifts plans to general device Hamiltonians with drive vectors and local corrections; it is not a calibrated backend model.

## Layer 4: Benchmark and evidence

Benchmark records distinguish manifests, metrics, reports, and evidence. A manifest is not a result.

## Layer 5: Governance and documentation

Governance documents define how contributors propose work, how maintainers review claims, and how scope is controlled.
