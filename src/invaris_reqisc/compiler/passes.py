"""Compiler passes over canonical-gate circuit state.

Passes consume a dictionary state for pipeline compatibility.  When the
state contains ``gates`` as a sequence of
:class:`~invaris_reqisc.compiler.circuit.CanonicalGate`, each pass performs
its implemented analysis or transformation and records the result under a
named key.  Missing circuit input is reported explicitly rather than being
treated as an optimization result.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from invaris_reqisc.compiler.circuit import CanonicalGate
from invaris_reqisc.compiler.routing import Topology, mirroring_sabre_route
from invaris_reqisc.compiler.synthesis import analyze_hierarchical_synthesis
from invaris_reqisc.compiler.templates import analyze_three_qubit_templates


@dataclass(frozen=True)
class PassOutput:
    """Structured output emitted by a compiler pass."""

    pass_name: str
    payload: dict[str, Any]
    notes: tuple[str, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict[str, Any]:
        """Return a serializable pass output."""

        return {
            "pass_name": self.pass_name,
            "payload": dict(self.payload),
            "notes": list(self.notes),
        }


class CompilerPass(ABC):
    """Base interface for compiler workflow passes."""

    name: str

    @abstractmethod
    def run(self, state: dict[str, Any]) -> PassOutput:
        """Run the pass and return a structured output."""


def _gates_from_state(state: dict[str, Any]) -> tuple[CanonicalGate, ...] | None:
    gates = state.get("gates")
    if gates is None:
        return None
    if isinstance(gates, Sequence) and all(isinstance(gate, CanonicalGate) for gate in gates):
        return tuple(gates)
    raise TypeError("state['gates'] must be a sequence of CanonicalGate records")


class ProgramAwareTemplatePass(CompilerPass):
    """Extract repeated three-qubit patterns for template synthesis."""

    name = "program-aware-template"

    def run(self, state: dict[str, Any]) -> PassOutput:
        output = dict(state)
        gates = _gates_from_state(state)
        if gates is None:
            output["template_analysis"] = None
            return PassOutput(
                self.name,
                output,
                ("No canonical-gate circuit was supplied; template analysis was skipped.",),
            )
        analysis = analyze_three_qubit_templates(gates)
        output["template_analysis"] = analysis.as_dict()
        output["template_candidates"] = [pattern.as_dict() for pattern in analysis.patterns]
        return PassOutput(
            self.name,
            output,
            (
                "Extracted distinct three-qubit patterns and reuse counts; "
                "approximate synthesis of each pattern is not performed.",
            ),
        )


class HierarchicalSynthesisPass(CompilerPass):
    """Fuse same-pair gates and partition the circuit for synthesis."""

    name = "hierarchical-synthesis"

    def __init__(self, *, partition_width: int = 3, synthesis_threshold: int = 4) -> None:
        self.partition_width = partition_width
        self.synthesis_threshold = synthesis_threshold

    def run(self, state: dict[str, Any]) -> PassOutput:
        output = dict(state)
        gates = _gates_from_state(state)
        if gates is None:
            output["hierarchical_synthesis_analysis"] = None
            return PassOutput(
                self.name,
                output,
                ("No canonical-gate circuit was supplied; hierarchical analysis was skipped.",),
            )
        analysis = analyze_hierarchical_synthesis(
            gates,
            partition_width=self.partition_width,
            synthesis_threshold=self.synthesis_threshold,
        )
        output["gates"] = analysis.fused_gates
        output["hierarchical_synthesis_analysis"] = analysis.as_dict()
        return PassOutput(
            self.name,
            output,
            (
                "Applied same-pair SU(4) fusion and width-bounded partitioning; "
                "candidate blocks still require a numerical synthesis backend.",
            ),
        )


class SU4AwareRoutingPass(CompilerPass):
    """Route a canonical-gate circuit with SWAP-absorption scoring."""

    name = "su4-aware-routing"

    def run(self, state: dict[str, Any]) -> PassOutput:
        output = dict(state)
        gates = _gates_from_state(state)
        topology = state.get("topology")
        if gates is None or topology is None:
            output["routing_result"] = None
            return PassOutput(
                self.name,
                output,
                ("A canonical-gate circuit and topology are required for routing.",),
            )
        if not isinstance(topology, Topology):
            raise TypeError("state['topology'] must be a Topology")
        initial_mapping = state.get("initial_mapping")
        result = mirroring_sabre_route(
            gates,
            topology,
            initial_mapping=initial_mapping,
        )
        output["gates"] = result.gates
        output["final_mapping"] = result.final_mapping
        output["routing_result"] = result.as_dict()
        return PassOutput(
            self.name,
            output,
            ("Routed with greedy front-layer distance scoring and last-mapped SWAP absorption.",),
        )
