from invaris_reqisc.gates import (
    WeylCoordinate,
    canonical_gate_matrix,
    kak_decomposition,
    rotation_x,
    rotation_y,
    rotation_z,
)
from invaris_reqisc.gates.matrix import kronecker, matmul

coordinate = WeylCoordinate(0.55, 0.25, -0.05)
unitary = matmul(
    kronecker(rotation_x(0.3), rotation_y(-0.7)),
    matmul(
        canonical_gate_matrix(coordinate),
        kronecker(rotation_z(1.1), rotation_x(-0.2)),
    ),
)
decomposition = kak_decomposition(unitary)
print("coordinate:", decomposition.coordinate.as_tuple())
print("reconstruction error:", decomposition.reconstruction_error(unitary))
print("global phase:", decomposition.global_phase)
