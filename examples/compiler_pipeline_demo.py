import math

from invaris_reqisc.compiler import (
    CanonicalGate,
    HierarchicalSynthesisPass,
    Pipeline,
    ProgramAwareTemplatePass,
    SU4AwareRoutingPass,
    Topology,
)
from invaris_reqisc.gates import WeylCoordinate

coordinate = WeylCoordinate(math.pi / 4, 0.0, 0.0)
gates = (
    CanonicalGate("first", (1, 2), coordinate),
    CanonicalGate("second", (0, 2), coordinate),
)
pipeline = Pipeline(
    [ProgramAwareTemplatePass(), HierarchicalSynthesisPass(), SU4AwareRoutingPass()]
)
result = pipeline.run({"gates": gates, "topology": Topology([(0, 1), (1, 2)])})
print("absorbed swaps:", result.final_state["routing_result"]["absorbed_swap_count"])
print("final mapping:", result.final_state["final_mapping"])
