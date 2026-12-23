from invaris_reqisc.compiler import (
    HierarchicalSynthesisPass,
    Pipeline,
    ProgramAwareTemplatePass,
    SU4AwareRoutingPass,
)


def test_pipeline_reports_missing_circuit_explicitly() -> None:
    pipeline = Pipeline(
        [ProgramAwareTemplatePass(), HierarchicalSynthesisPass(), SU4AwareRoutingPass()]
    )
    result = pipeline.run({"program": "demo"})
    assert len(result.pass_outputs) == 3
    assert result.final_state["template_analysis"] is None
    assert result.final_state["hierarchical_synthesis_analysis"] is None
    assert result.final_state["routing_result"] is None
