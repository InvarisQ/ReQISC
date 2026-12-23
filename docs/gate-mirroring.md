# Gate Mirroring

Near-identity canonical gates can require very large local drives when they
are realized in optimal time. Gate mirroring appends a logical SWAP, moving
the coordinate away from the identity corner of the Weyl chamber, and leaves
the SWAP to be absorbed by qubit-mapping bookkeeping.

## Near-identity criterion

A coordinate is screened by its L1 norm, `abs(x) + abs(y) + abs(z)`. The
threshold is hardware-dependent and must be chosen from the drive range a
device can calibrate reliably.

## Mirror transformation

For a canonical coordinate `(x, y, z)`, the mirrored coordinate is:

- `(pi/4 - z, pi/4 - y, x - pi/4)` when `z >= 0`;
- `(pi/4 + z, pi/4 - y, pi/4 - x)` when `z < 0`.

The result is folded back into canonical Weyl-chamber form. Mirrored gate
records carry `logical_swap_absorption_required` metadata so routing and
mapping layers do not silently drop the appended SWAP.

## Scope

The transformation and absorption accounting are implemented. Device
calibration of the mirrored gate and experimental validation remain outside
the current package.
