"""The graph that CI actually ships must import and compile."""

from src.agent.workflow import build_workflow


def test_workflow_compiles_with_the_four_steps():
    compiled = build_workflow().compile()
    nodes = set(compiled.get_graph().nodes)
    for name in ("plan", "checklist", "execute", "validate", "summary"):
        assert name in nodes, f"missing node {name}: {sorted(nodes)}"
