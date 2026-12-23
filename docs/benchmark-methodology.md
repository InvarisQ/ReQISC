# Benchmark Methodology

## Principles

Benchmarks must be reproducible, scoped, and evidence-backed. A manifest is not a result, and a result is not a general performance claim.

## Required fields

A benchmark should identify workload, hardware profile, compiler configuration, metrics, software version, environment, and random seeds where applicable.

## Metrics

Current metrics include two-qubit gate count, two-qubit depth, pulse-duration estimate, distinct SU(4) count, inserted/absorbed SWAP counts, template-pattern counts, and hierarchical candidate-block counts. The deterministic harness compares greedy and bidirectional routing on seeded random-pair, QFT-like, and layered circuits over line, ring, and grid topologies.

## No unsupported claims

Do not merge benchmark comparisons unless the repository contains the manifest, execution method, result record, and evidence needed to reproduce them.
