import math

from invaris_reqisc.gates import WeylCoordinate, weyl_coordinates
from invaris_reqisc.hardware import CouplingHamiltonian, gate_scheme_unitary, solve_gate_scheme

plan = solve_gate_scheme(
    WeylCoordinate(math.pi / 4, 0.0, 0.0),
    CouplingHamiltonian.xy(1.0),
)
print("subscheme:", plan.subscheme)
print("duration:", plan.duration)
print("drive amplitudes:", plan.drive_amplitudes)
print("simulated coordinate:", weyl_coordinates(gate_scheme_unitary(plan)).as_tuple())
