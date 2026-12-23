# SU(4) Representations

The package represents a two-qubit operation by its canonical Weyl coordinate
`(x, y, z)`, using the convention
`Can(x, y, z) = exp(-i(x XX + y YY + z ZZ))`.

## Implemented operations

- Weyl-chamber membership checks, including the `z >= 0` condition on the
  `x = pi/4` face.
- Canonicalization of equivalent coordinates under permutation, `pi/2`
  shifts, and even sign changes.
- Construction of the canonical-gate matrix.
- Extraction of the Weyl coordinate from an arbitrary 4x4 two-qubit unitary
  through the magic-basis invariant.
- Local-equivalence comparison by extracted coordinate.
- Full KAK decomposition into SU(2) local factors, a canonical gate, and a global phase, including degenerate chamber boundaries.
- Named coordinates for identity, CNOT/CZ, iSWAP, square-root iSWAP, SWAP,
  square-root SWAP, and the B gate.

## Limitations

Local factors are not unique at degenerate chamber boundaries. The returned
factors are one valid SU(2) representative set, verified by reconstruction
against the input unitary.
