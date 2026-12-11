import agentspeak as asp
import pytest
from agentspeak import runtime, stdlib

from spade_bdi.bdi import BDIAgent, _record_plan_sources
from spade_bdi.tracing import (
    TracedActions,
    TracedAgent,
    event_text,
    literal_source,
    literal_text,
)

PROGRAM = """count(0).
!start.
+!start : count(X) & X < 2 <- .print("count", X); -+count(X+1); !start.
+!start <- .print("done"); !finish.
@fin +!finish <- +finished.
"""


class Recorder:
    def __init__(self):
        self.events = []

    def __call__(self, kind, **data):
        self.events.append((kind, data))

    def kinds(self):
        return [kind for kind, _ in self.events]

    def of(self, kind):
        return [data for k, data in self.events if k == kind]


def build(program=PROGRAM, actions=None):
    env = runtime.Environment()
    ast_agent, agent = env._build_agent(
        asp.StringSource("<test>", program),
        TracedActions(actions or asp.Actions(stdlib.actions)),
        agent_cls=TracedAgent,
        name="test",
    )
    _record_plan_sources(agent, ast_agent)
    agent.number_plans()
    agent.adopt_intentions()
    recorder = Recorder()
    agent.publish = recorder
    return agent, recorder


def run(agent, steps=100):
    for _ in range(steps):
        if not agent.step():
            break


def test_texts_of_terms():
    belief = asp.Literal("price", (3,)).with_annotation(
        asp.Literal("source", (asp.Literal("seller"),))
    )
    assert literal_text(belief) == "price(3)"
    assert literal_source(belief) == "seller"
    assert literal_source(asp.Literal("x")) == "self"
    assert event_text(asp.Trigger.addition, asp.GoalType.achievement, belief) == (
        "+!price(3)"
    )


def test_the_reasoning_is_traced(capsys):
    agent, recorder = build()
    run(agent)

    prints = [data["text"] for data in recorder.of("bdi.action")]
    assert prints == ["count 0", "count 1", "done"]
    assert [d["belief"] for d in recorder.of("bdi.belief.added")] == [
        "count(1)",
        "count(2)",
        "finished",
    ]
    assert [d["belief"] for d in recorder.of("bdi.belief.removed")] == [
        "count(0)",
        "count(1)",
    ]
    selected = recorder.of("bdi.plan.selected")
    assert [(d["intention"], d["parent"], d["plan"]["line"]) for d in selected] == [
        (2, 1, 3),
        (3, 2, 4),
        (4, 3, 5),
    ]
    # the context is the one written in the program
    assert selected[0]["context"] == "(count(X) & (X < 2))"
    assert selected[2]["plan"]["label"] == "fin"
    finished = [d["intention"] for d in recorder.of("bdi.intention.finished")]
    assert finished == [4, 3, 2, 1]
    # the actions and beliefs tell which intention did them, and where
    first_print = recorder.of("bdi.action")[0]
    assert (first_print["intention"], first_print["line"]) == (1, 3)
    assert recorder.of("bdi.belief.added")[0]["parent"] == 1
    # the initial intention was adopted, and its plan counted
    assert agent.plan_uses[1] == 2 and agent.plan_uses[2] == 1
    assert agent.cycles > 0


def test_a_goal_without_plan_is_a_failure():
    agent, recorder = build("+!known <- true.")
    with pytest.raises(asp.AslError):
        agent.call(
            asp.Trigger.addition,
            asp.GoalType.achievement,
            asp.Literal("unknown"),
            runtime.Intention(),
        )
    assert recorder.of("bdi.goal")[0]["event"] == "+!unknown"
    assert "no applicable plan" in recorder.of("bdi.goal.failed")[0]["error"]


def test_a_failing_intention_is_traced():
    agent, recorder = build("!go.\n+!go <- .print(1); .fail.\n")
    with pytest.raises((asp.AslError, asp.AggregatedError)):
        run(agent)
    failure = recorder.of("bdi.intention.failed")[0]
    assert failure["event"] == "+!go"
    assert failure["line"] == 2
    assert failure["error"] == "plan failure"


def test_a_python_error_in_an_action_is_traced():
    actions = asp.Actions(stdlib.actions)

    @actions.add(".boom", 0)
    def _boom(agent, term, intention):
        raise ZeroDivisionError("division by zero")
        yield

    agent, recorder = build("!go.\n+!go <- .boom.\n", actions)
    with pytest.raises(asp.AggregatedError):
        run(agent)
    error = recorder.of("bdi.intention.failed")[0]["error"]
    assert error == "ZeroDivisionError: division by zero"


def test_custom_actions_are_traced():
    actions = asp.Actions(stdlib.actions)

    @actions.add_function(".square", (int,))
    def _square(x):
        return x * x

    agent, recorder = build("!go.\n+!go <- .square(3, Y); +result(Y).\n", actions)
    run(agent)
    action = recorder.of("bdi.action")[0]
    assert action["action"] == ".square"
    assert action["args"][0] == "3"
    assert recorder.of("bdi.belief.added")[0]["belief"] == "result(9)"


def test_without_publish_nothing_is_traced():
    agent, recorder = build()
    agent.publish = None
    run(agent)
    assert recorder.events == []
    assert ("finished", 0) in agent.beliefs


def test_bdi_agent_publishes_its_reasoning(tmp_path):
    asl = tmp_path / "agent.asl"
    asl.write_text(PROGRAM)
    agent = BDIAgent("tracer@localhost", "secret", str(asl))
    if not hasattr(agent, "events"):
        pytest.skip("SPADE without events")
    run(agent.bdi_agent)

    kinds = [e.kind for e in agent.events.list(kinds=["bdi"])]
    assert kinds[:2] == ["bdi.asl.loaded", "bdi.state"]
    assert "bdi.plan.selected" in kinds and "bdi.intention.finished" in kinds
    assert agent.asl_source == PROGRAM

    agent.pause_bdi()
    agent.pause_bdi()  # only one event
    assert [e.data for e in agent.events.list(kinds=["bdi.state"])][-1] == {
        "enabled": False
    }
    assert len(agent.events.list(kinds=["bdi.state"])) == 2


def test_bdi_agent_without_trace(tmp_path):
    asl = tmp_path / "agent.asl"
    asl.write_text(PROGRAM)
    agent = BDIAgent("quiet@localhost", "secret", str(asl), trace=False)
    run(agent.bdi_agent)
    assert agent.bdi_agent.publish is None
    if hasattr(agent, "events"):
        assert agent.events.list(kinds=["bdi"]) == []
        assert "bdi" not in getattr(agent.web.dashboard, "extensions", {})


def test_a_plan_told_by_another_agent_is_traced():
    agent, recorder = build("!go.\n+!go <- +started.\n")
    run(agent)
    told = asp.Literal(
        "plain_text", ("+!greet : friendly <- +greeted.",)
    ).with_annotation(asp.Literal("source", (asp.Literal("alice@localhost"),)))
    agent.call(asp.Trigger.addition, asp.GoalType.tellHow, told, runtime.Intention())

    [plans] = recorder.of("bdi.plans")
    assert plans["source"] == "alice@localhost"
    assert plans["plans"] == 2

    # the new plan is used, and the trace shows its context
    agent.call(
        asp.Trigger.addition,
        asp.GoalType.belief,
        asp.Literal("friendly"),
        runtime.Intention(),
    )
    agent.call(
        asp.Trigger.addition,
        asp.GoalType.achievement,
        asp.Literal("greet"),
        runtime.Intention(),
    )
    run(agent)
    selected = recorder.of("bdi.plan.selected")[-1]
    assert selected["event"] == "+!greet"
    assert selected["context"] == "friendly"
    assert ("greeted", 0) in agent.beliefs


def test_the_lines_of_subgoals_and_branches_are_traced():
    program = (
        "!go.\n"  # 1
        "+!go <-\n"  # 2
        "    !!later;\n"  # 3
        "    if (false) {\n"  # 4
        '        .print("never");\n'  # 5
        "    } else {\n"  # 6
        '        .print("else");\n'  # 7
        "    }.\n"  # 8
        "+!later <- +done.\n"  # 9
    )
    agent, recorder = build(program)
    run(agent)

    later = [d for d in recorder.of("bdi.goal") if d["event"] == "+!later"]
    assert later and later[0]["line"] == 3
    [action] = [d for d in recorder.of("bdi.action") if d["action"] == ".print"]
    assert action["line"] == 7
    assert ("done", 0) in agent.beliefs
