import asyncio
from collections import deque
from types import SimpleNamespace
from unittest.mock import patch

import agentspeak as asp
from agentspeak import runtime, stdlib
import pytest
from spade.message import Message

from spade_bdi.bdi_behaviour import BDIBehaviour


def make_behaviour(asl=""):
    env = runtime.Environment()
    bdi_agent = env.build_agent(
        asp.StringSource("<test>", asl), asp.Actions(stdlib.actions), name="test"
    )
    behaviour = BDIBehaviour()
    behaviour.agent = SimpleNamespace(
        bdi_enabled=True, bdi_agent=bdi_agent, bdi_intention_buffer=deque()
    )
    behaviour.queue = asyncio.Queue()
    return behaviour


def message(body, ilf_type="tell"):
    return Message(
        sender="sender@example.com",
        body=body,
        metadata={"performative": "BDI", "ilf_type": ilf_type},
    )


def test_malformed_messages_do_not_stop_subsequent_reasoning():
    async def run():
        behaviour = make_behaviour()
        for invalid in (
            message("hello(1"),
            message("hello", "unknown"),
            message(None),
            message("missing_plan", "achieve"),
            message("", "tellHow"),
            message("not_a_plan", "tellHow"),
            message("+!a <- [1,2].", "tellHow"),
            message("hello({'key': 1})"),
        ):
            await behaviour.queue.put(invalid)
        await behaviour.queue.put(message('hello("Hola, mundo")'))

        with patch("spade_bdi.bdi_behaviour.logger") as logger:
            for _ in range(9):
                await behaviour.run()

        assert logger.warning.call_count == 8
        assert behaviour.get_belief_value("hello") == ("Hola, mundo",)
        assert not behaviour.agent.bdi_intention_buffer

    asyncio.run(run())


def test_valid_belief_and_goal_messages_change_real_agent_state():
    async def run():
        behaviour = make_behaviour("+!greet(X) <- +greeted(X).")
        for incoming in (
            message('name("Alice")'),
            message('name("Alice")', "untell"),
            message('greet("Alice")', "achieve"),
        ):
            await behaviour.queue.put(incoming)
            await behaviour.run()
        await behaviour.run()

        assert not behaviour.agent.bdi_agent.beliefs[("name", 1)]
        assert behaviour.get_belief_value("greeted") == ("Alice",)

    asyncio.run(run())


def test_nested_message_and_list_are_real_agentspeak_terms():
    async def run():
        behaviour = make_behaviour()
        original = asp.Literal(
            "item", (asp.Literal("person", ("A, B",)), (asp.Literal("red"), 2))
        )
        await behaviour.queue.put(message(asp.asl_str(original)))
        await behaviour.run()

        belief = next(iter(behaviour.agent.bdi_agent.beliefs[("item", 2)]))
        assert belief.args == (
            asp.Literal("person", ("A, B",)),
            (asp.Literal("red"), 2),
        )
        assert (
            asp.Literal("source", (asp.Literal("sender@example.com"),)) in belief.annots
        )

    asyncio.run(run())


def test_valid_tell_how_plan_can_be_used_by_a_later_goal():
    async def run():
        behaviour = make_behaviour()
        await behaviour.queue.put(message("+!greet(X) <- +greeted(X).", "tellHow"))
        await behaviour.run()
        await behaviour.queue.put(message('greet("Alice")', "achieve"))
        await behaviour.run()
        await behaviour.run()

        assert behaviour.get_belief_value("greeted") == ("Alice",)

    asyncio.run(run())


def test_unexpected_internal_errors_are_not_silenced():
    async def run():
        behaviour = make_behaviour()
        with patch.object(
            behaviour.agent.bdi_agent, "step", side_effect=RuntimeError("bug")
        ):
            with pytest.raises(RuntimeError, match="bug"):
                await behaviour.run()

    asyncio.run(run())


def test_messages_are_isolated_between_agents():
    async def run():
        first = make_behaviour()
        second = make_behaviour()
        await first.queue.put(message("item(first)"))
        await second.queue.put(message("item(second)"))
        await first.run()
        await second.run()

        assert first.get_belief_value("item") == ("first",)
        assert second.get_belief_value("item") == ("second",)

    asyncio.run(run())


def test_get_belief_value_preserves_structured_arguments():
    async def run():
        behaviour = make_behaviour()
        await behaviour.queue.put(message('item("A, B", nested(1, 2), [1, 2])'))
        await behaviour.run()
        await behaviour.queue.put(message("empty"))
        await behaviour.run()

        assert behaviour.get_belief_value("item") == ("A, B", "nested(1, 2)", "[1, 2]")
        assert behaviour.get_belief_value("empty") == ()
        assert behaviour.get_belief_value("absent") is None

    asyncio.run(run())
