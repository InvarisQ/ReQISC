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
- Named coordinates for identity, CNOT/CZ, iSWAP, square-root iSWAP, SWAP,
  square-root SWAP, and the B gate.

## Limitations

Coordinate extraction does not recover the surrounding local one-qubit KAK
factors. A complete decomposition that returns those factors, with stable
handling of degenerate chamber boundaries, remains planned work.
