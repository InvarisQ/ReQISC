"""Compiler analysis and transformation passes."""

from invaris_reqisc.compiler.circuit import (
    CanonicalGate,
    CircuitBlock,
    cnot_lower_bound,
    distinct_coordinates,
    fuse_adjacent_same_pair,
    mirror_near_identity_gates,
    partition_circuit_blocks,
    partition_compactness,
    su4_lower_bound,
    two_qubit_depth,
)
from invaris_reqisc.compiler.passes import (
    CompilerPass,
    HierarchicalSynthesisPass,
    PassOutput,
    ProgramAwareTemplatePass,
    SU4AwareRoutingPass,
)
from invaris_reqisc.compiler.pipeline import Pipeline, PipelineResult
from invaris_reqisc.compiler.routing import (
    RoutingConfig,
    RoutingPlan,
    RoutingResult,
    Topology,
    bidirectional_mirroring_sabre_route,
    degree_based_initial_mapping,
    mirroring_sabre_route,
)
from invaris_reqisc.compiler.synthesis import (
    HierarchicalSynthesisAnalysis,
    SynthesisPlan,
    analyze_hierarchical_synthesis,
)
from invaris_reqisc.compiler.templates import (
    TemplateAnalysis,
    TemplateCandidate,
    ThreeQubitPattern,
    analyze_three_qubit_templates,
)

__all__ = [
    "CanonicalGate",
    "CircuitBlock",
    "CompilerPass",
    "HierarchicalSynthesisAnalysis",
    "HierarchicalSynthesisPass",
    "PassOutput",
    "Pipeline",
    "PipelineResult",
    "ProgramAwareTemplatePass",
    "RoutingConfig",
    "RoutingPlan",
    "RoutingResult",
    "SU4AwareRoutingPass",
    "SynthesisPlan",
    "TemplateAnalysis",
    "TemplateCandidate",
    "ThreeQubitPattern",
    "Topology",
    "analyze_hierarchical_synthesis",
    "bidirectional_mirroring_sabre_route",
    "analyze_three_qubit_templates",
    "cnot_lower_bound",
    "degree_based_initial_mapping",
    "distinct_coordinates",
    "fuse_adjacent_same_pair",
    "mirror_near_identity_gates",
    "mirroring_sabre_route",
    "partition_circuit_blocks",
    "partition_compactness",
    "su4_lower_bound",
    "two_qubit_depth",
]
