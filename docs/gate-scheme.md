# Optimal-Time Gate Scheme

`solve_gate_scheme` plans a canonical gate under a coupling Hamiltonian
`a XX + b YY + c ZZ`, after conversion to normal-form coefficients
`a >= b >= abs(c)`.

## Duration

The solver evaluates the direct coordinate and its locally equivalent
mirrored coordinate, then selects the smaller optimal-time bound. Durations
are expressed in inverse units of the coupling coefficients. Under XY
coupling `(g/2)(XX + YY)`, a CNOT-class gate has duration `pi / (2g)`.

## Execution modes

- **ND** (no detuning): drive parameters are obtained from the sinc
  equations, selecting the smallest admissible root.
- **EA+ / EA-** (equal amplitude): the transcendental equation is solved by
  grid initialization followed by local refinement. Among valid roots, the
  plan with the smallest amplitude-plus-detuning penalty is selected.

`gate_scheme_unitary` simulates the solved Hamiltonian so tests can extract
the resulting Weyl coordinate and compare it with the execution coordinate.

## Scope limits

Canonical-frame plans can be lifted to a general device Hamiltonian through
coupling-tensor canonicalization. The device-frame solver rotates local
drive vectors into the device frame, subtracts static local fields from the
applied drives, and returns surrounding SU(2) corrections for an arbitrary
target unitary. It assumes arbitrary local drive vectors are available.
Calibrating pulse parameters on hardware, constrained drive axes, leakage,
crosstalk, and pulse distortion remain outside the model. Model durations are
not measured device performance.
