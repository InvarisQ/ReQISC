"""Hierarchical-synthesis structural analysis.

The implemented layer performs same-pair SU(4) fusion, width-bounded
partitioning, compactness scoring, and resource-bound accounting.  Numerical
approximate synthesis of a three-qubit block is intentionally not claimed:
blocks that cross the synthesis threshold are reported as candidates for a
future synthesis backend with an explicit precision target.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from invaris_reqisc.compiler.circuit import (
    CanonicalGate,
    CircuitBlock,
    cnot_lower_bound,
    fuse_adjacent_same_pair,
    partition_circuit_blocks,
    partition_compactness,
    su4_lower_bound,
)


@dataclass(frozen=True)
class SynthesisPlan:
    """Description of a synthesis strategy and its implementation status."""

    name: str
    scope: str
    implemented: bool = False

    def require_implemented(self) -> None:
        """Raise when a plan is not implemented."""

        if not self.implemented:
            raise NotImplementedError(f"Synthesis plan '{self.name}' is not implemented")


@dataclass(frozen=True)
class HierarchicalSynthesisAnalysis:
    """Fusion and partitioning result for one canonical-gate circuit."""

    original_gate_count: int
    fused_gates: tuple[CanonicalGate, ...]
    blocks: tuple[CircuitBlock, ...]
    compactness: float
    synthesis_candidate_blocks: tuple[int, ...]
    partition_width: int
    synthesis_threshold: int

    @property
    def fused_gate_count(self) -> int:
        """Return the gate count after same-pair fusion."""

        return len(self.fused_gates)

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable analysis record."""

        return {
            "original_gate_count": self.original_gate_count,
            "fused_gate_count": self.fused_gate_count,
            "fused_gates": [gate.as_dict() for gate in self.fused_gates],
            "blocks": [block.as_dict() for block in self.blocks],
            "compactness": self.compactness,
            "synthesis_candidate_blocks": self.synthesis_candidate_blocks,
            "partition_width": self.partition_width,
            "synthesis_threshold": self.synthesis_threshold,
            "su4_lower_bound_3q": su4_lower_bound(3),
            "cnot_lower_bound_3q": cnot_lower_bound(3),
        }


def analyze_hierarchical_synthesis(
    gates: Sequence[CanonicalGate],
    *,
    partition_width: int = 3,
    synthesis_threshold: int = 4,
) -> HierarchicalSynthesisAnalysis:
    """Fuse, partition, and score a circuit for hierarchical synthesis.

    The defaults use three-qubit partitions and a threshold of four SU(4)
    gates, matching the empirical granularity reported for this compiler
    structure.  A block is a synthesis candidate when its fused gate count
    exceeds the threshold.
    """

    if synthesis_threshold < 0:
        raise ValueError("synthesis_threshold must be nonnegative")
    fused = fuse_adjacent_same_pair(gates)
    blocks = partition_circuit_blocks(fused, max_width=partition_width)
    candidates = tuple(
        index for index, block in enumerate(blocks) if block.gate_count > synthesis_threshold
    )
    return HierarchicalSynthesisAnalysis(
        original_gate_count=len(gates),
        fused_gates=fused,
        blocks=blocks,
        compactness=partition_compactness(blocks),
        synthesis_candidate_blocks=candidates,
        partition_width=partition_width,
        synthesis_threshold=synthesis_threshold,
    )
