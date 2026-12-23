# Compiler Pipeline

The pipeline applies three passes to a sequence of `CanonicalGate` records:

1. **Program-aware template analysis** partitions the circuit into
   three-qubit blocks, extracts repeated patterns up to qubit relabeling, and
   reports reuse and distinct-coordinate counts.
2. **Hierarchical synthesis analysis** fuses adjacent same-pair SU(4)
   operations by explicit matrix multiplication, partitions the fused circuit
   at width three, scores partition compactness, and marks blocks above the
   synthesis threshold.
3. **SU(4)-aware routing** maps the circuit onto a coupling topology with
   greedy front-layer distance scoring. A SWAP that can be absorbed into the
   last mapped gate on the same physical pair updates that gate's coordinate
   instead of adding a separate two-qubit operation.

## Scope limits

Numerical approximate synthesis of three-qubit blocks is not implemented;
candidate blocks are reported for a future synthesis backend. Routing is a
bounded greedy implementation and does not reproduce the full SABRE
lookahead, decay, or bidirectional-search machinery. Pass notes state these
limits in every result.
