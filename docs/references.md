# References

## Primary research basis

Zhaohui Yang, Dawei Ding, Qi Ye, Cupjin Huang, Jianxin Chen, and Yuan Xie.
*Reconfigurable Quantum Instruction Set Computers for High Performance
Attainable on Hardware*. arXiv:2511.06746 [quant-ph], version 2, 14 February
2026. https://arxiv.org/abs/2511.06746

The arXiv record lists the work as a conference paper at ASPLOS 2026. Cite
the paper for the ReQISC architecture, gate scheme, compiler design, and
reported evaluation results. Cite this repository only for the software
implementation contained here.

## Implementation map

| Research component | Repository status |
| --- | --- |
| Canonical decomposition and Weyl chamber | Implemented for coordinate extraction and canonicalization. Local one-qubit KAK factors are not recovered. |
| Optimal-time gate scheme | Implemented in the canonical coupling frame, including duration selection and no-detuning/equal-amplitude drive solving. Device-frame local corrections and calibration are planned. |
| Near-identity gate mirroring | Implemented coordinate transformation and mapping-absorption metadata. |
| Program-aware template synthesis | Implemented three-qubit pattern extraction, reuse counting, and distinct-coordinate accounting. Numerical template synthesis is planned. |
| Hierarchical synthesis | Implemented same-pair fusion, width-three partitioning, compactness scoring, and resource-bound accounting. Numerical approximate synthesis is planned. |
| Mirroring-SABRE routing | Implemented bounded greedy routing with front-layer distance scoring and last-mapped SWAP absorption. Full SABRE lookahead, decay, and bidirectional search are planned. |
| Hardware evaluation | Not reproduced. Repository durations are model estimates, not measured device results. |

## Additional background

- J. Zhang, J. Vala, S. Sastry, and K. B. Whaley. "Geometric theory of
  nonlocal two-qubit operations." *Physical Review A* 67, 042313 (2003).
- G. Li, Y. Ding, and Y. Xie. "Tackling the qubit mapping problem for
  NISQ-era quantum devices." *Proceedings of the Twenty-Fourth International
  Conference on Architectural Support for Programming Languages and Operating
  Systems*, 1001-1014 (2019).
