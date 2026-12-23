"""Program-aware three-qubit pattern extraction.

Template-based synthesis first identifies repeated three-qubit intermediate
representations, ignoring absolute qubit indices, and only then spends
synthesis effort on each distinct pattern.  This module implements the
extraction and accounting layer: pattern signatures, reuse counts, and the
distinct-coordinate count that proxies calibration burden.  It does not
claim to perform approximate synthesis of a pattern.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from invaris_reqisc.compiler.circuit import (
    CanonicalGate,
    distinct_coordinates,
    partition_circuit_blocks,
)

PatternSignature = tuple[tuple[str, tuple[int, int], tuple[float, float, float]], ...]


@dataclass(frozen=True)
class TemplateCandidate:
    """A repeated three-qubit pattern candidate for template synthesis."""

    name: str
    description: str
    required_evidence: str = "tests, references, and benchmark manifest"


@dataclass(frozen=True)
class ThreeQubitPattern:
    """One distinct three-qubit pattern and its reuse count."""

    signature: PatternSignature
    occurrences: int
    gate_count: int
    qubits: tuple[int, ...]

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable pattern record."""

        return {
            "signature": self.signature,
            "occurrences": self.occurrences,
            "gate_count": self.gate_count,
            "qubits": self.qubits,
        }


@dataclass(frozen=True)
class TemplateAnalysis:
    """Reuse and calibration accounting for three-qubit patterns."""

    patterns: tuple[ThreeQubitPattern, ...]
    total_blocks: int
    distinct_coordinate_count: int

    @property
    def distinct_pattern_count(self) -> int:
        """Return the number of distinct three-qubit patterns."""

        return len(self.patterns)

    @property
    def reuse_factor(self) -> float:
        """Return blocks per distinct pattern, or zero when there are none."""

        if not self.patterns:
            return 0.0
        return self.total_blocks / len(self.patterns)

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable analysis record."""

        return {
            "patterns": [pattern.as_dict() for pattern in self.patterns],
            "total_blocks": self.total_blocks,
            "distinct_pattern_count": self.distinct_pattern_count,
            "distinct_coordinate_count": self.distinct_coordinate_count,
            "reuse_factor": self.reuse_factor,
        }


def _pattern_signature(gates: Sequence[CanonicalGate]) -> PatternSignature:
    relabel: dict[int, int] = {}
    signature: list[tuple[str, tuple[int, int], tuple[float, float, float]]] = []
    for gate in gates:
        relative_qubits: list[int] = []
        for qubit in gate.qubits:
            if qubit not in relabel:
                relabel[qubit] = len(relabel)
            relative_qubits.append(relabel[qubit])
        rounded = tuple(round(value, 10) for value in gate.coordinate.as_tuple())
        coordinate = (rounded[0], rounded[1], rounded[2])
        signature.append((gate.name, (relative_qubits[0], relative_qubits[1]), coordinate))
    return tuple(signature)


def analyze_three_qubit_templates(
    gates: Sequence[CanonicalGate],
) -> TemplateAnalysis:
    """Extract repeated three-qubit patterns from a canonical-gate circuit.

    Blocks are the contiguous width-three partitions of the circuit.  A
    pattern signature retains gate names, relative qubit structure, and Weyl
    coordinates while discarding absolute qubit indices, which is the level
    at which a pre-synthesized template can be reused.
    """

    blocks = partition_circuit_blocks(gates, max_width=3)
    signatures: list[PatternSignature] = []
    block_qubits: dict[PatternSignature, tuple[int, ...]] = {}
    for block in blocks:
        block_gates = [gates[index] for index in block.gate_indices]
        signature = _pattern_signature(block_gates)
        signatures.append(signature)
        block_qubits.setdefault(signature, block.qubits)
    counts = Counter(signatures)
    patterns = tuple(
        ThreeQubitPattern(
            signature=signature,
            occurrences=count,
            gate_count=len(signature),
            qubits=block_qubits[signature],
        )
        for signature, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    )
    return TemplateAnalysis(
        patterns=patterns,
        total_blocks=len(blocks),
        distinct_coordinate_count=len(distinct_coordinates(gates)),
    )
