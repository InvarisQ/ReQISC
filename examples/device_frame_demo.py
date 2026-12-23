import math

from invaris_reqisc.gates import WeylCoordinate, canonical_gate_matrix
from invaris_reqisc.hardware import GeneralTwoQubitHamiltonian, solve_device_coordinate

hamiltonian = GeneralTwoQubitHamiltonian(
    ((0.05, 0.45, 0.10), (0.45, -0.05, -0.15), (0.10, -0.15, 0.25)),
    local_fields=((0.0, 0.05, 0.10), (-0.05, 0.0, 0.08)),
)
coordinate = WeylCoordinate(math.pi / 4, 0.0, 0.0)
plan = solve_device_coordinate(coordinate, hamiltonian)
print("canonical coefficients:", plan.frame.coefficients)
print("subscheme:", plan.canonical_plan.subscheme)
print("duration:", plan.duration)
print("applied drive vectors:", plan.applied_drive_vectors)
print(
    "reconstruction error:",
    plan.reconstruction_error(canonical_gate_matrix(coordinate)),
)
