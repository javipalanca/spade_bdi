import asyncio
from collections import deque
from types import SimpleNamespace
from unittest.mock import patch

import agentspeak as asp
from agentspeak import runtime, stdlib
import pytest
from spade.message import Message

from spade_bdi.bdi import _record_plan_sources
from spade_bdi.bdi_behaviour import BDIBehaviour


def make_behaviour(asl=""):
    env = runtime.Environment()
    ast_agent, bdi_agent = env._build_agent(
        asp.StringSource("<test>", asl), asp.Actions(stdlib.actions), name="test"
    )
    _record_plan_sources(bdi_agent, ast_agent)
    behaviour = BDIBehaviour()
    behaviour.agent = SimpleNamespace(
        bdi_enabled=True, bdi_agent=bdi_agent, bdi_intention_buffer=deque()
    )
    behaviour.queue = asyncio.Queue()
    return behaviour


def message(body, ilf_type="tell", sender="sender@example.com"):
    return Message(
        sender=sender,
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


@pytest.mark.parametrize(
    "query, expected",
    [
        ("hello", {"+!hello(X)", "+!hello(X, Y)", "+hello(X)"}),
        ("hello(X)", {"+!hello(X)", "+hello(X)"}),
        ("+!hello(X)", {"+!hello(X)"}),
        ("+!hello", set()),
    ],
)
def test_ask_how_matches_exact_event_and_arity(query, expected):
    async def run():
        behaviour = make_behaviour(
            "+!hello(X) <- +one(X).\n"
            "+!hello(X, Y) <- +two(X, Y).\n"
            "+hello(X) <- +seen(X).\n"
            "+!helloworld(X) <- +other(X)."
        )
        await behaviour.queue.put(message(query, "askHow"))
        with patch.object(behaviour, "send") as send:
            await behaviour.run()

        replies = [call.args[0] for call in send.await_args_list]
        assert {reply.body.split(" <-")[0] for reply in replies} == expected
        assert all(str(reply.to) == "sender@example.com" for reply in replies)
        assert all(reply.get_metadata("ilf_type") == "tellHow" for reply in replies)

    asyncio.run(run())


def test_ask_how_repeatedly_transfers_executable_plan_without_mutation():
    async def run():
        provider = make_behaviour("+!greet(person(X)) : ready(X) <- +greeted(X).")
        requester = make_behaviour('ready("Alice").')
        plan = provider.agent.bdi_agent.plans[
            (asp.Trigger.addition, asp.GoalType.achievement, "greet", 1)
        ][0]
        original_args = list(plan.args)
        replies = []

        async def deliver(reply):
            replies.append(reply.body)
            reply.sender = "provider@example.com"
            await requester.queue.put(reply)

        with patch.object(provider, "send", side_effect=deliver):
            for _ in range(2):
                await provider.queue.put(
                    message("+!greet(N)", "askHow", sender="requester@example.com")
                )
                await provider.run()

        assert len(replies) == 2
        assert replies[0] == replies[1]
        assert plan.args == original_args
        await requester.run()
        await requester.queue.put(message('greet(person("Alice"))', "achieve"))
        await requester.run()
        await requester.run()
        await requester.run()
        assert requester.get_belief_value("greeted") == ("Alice",)

    asyncio.run(run())


def test_ask_how_can_share_a_plan_received_via_tell_how():
    async def run():
        behaviour = make_behaviour()
        source = "+!hello(X) <- +greeted(X)."
        await behaviour.queue.put(message(source, "tellHow"))
        await behaviour.run()
        await behaviour.queue.put(message("+!hello(X)", "askHow"))
        with patch.object(behaviour, "send") as send:
            await behaviour.run()

        assert send.await_count == 1
        assert send.await_args.args[0].body == source

    asyncio.run(run())


def test_ask_how_preserves_variable_bindings_in_plan_context():
    async def run():
        provider = make_behaviour("+!greet(X) : ready(X) <- +greeted(X).")
        requester = make_behaviour('ready("Bob").')

        async def deliver(reply):
            reply.sender = "provider@example.com"
            await requester.queue.put(reply)

        with patch.object(provider, "send", side_effect=deliver):
            await provider.queue.put(message("+!greet(X)", "askHow"))
            await provider.run()

        await requester.run()
        await requester.queue.put(message('greet("Alice")', "achieve"))
        await requester.run()
        assert requester.get_belief_value("greeted") is None

        await requester.queue.put(message('ready("Alice")'))
        await requester.run()
        await requester.queue.put(message('greet("Alice")', "achieve"))
        await requester.run()
        await requester.run()
        assert requester.get_belief_value("greeted") == ("Alice",)

    asyncio.run(run())


def test_ask_how_preserves_multiple_plans_with_the_same_signature():
    async def run():
        behaviour = make_behaviour(
            "@first +!hello(X) <- +first(X).\n@second +!hello(X) <- +second(X)."
        )
        await behaviour.queue.put(message("+!hello(X)", "askHow"))
        with patch.object(behaviour, "send") as send:
            await behaviour.run()

        sources = [call.args[0].body for call in send.await_args_list]
        assert len(sources) == 2
        assert any("@first" in source and "+first(X)" in source for source in sources)
        assert any("@second" in source and "+second(X)" in source for source in sources)

    asyncio.run(run())


def test_ask_how_agents_are_isolated_and_do_not_patch_runtime():
    async def run():
        first = make_behaviour("+!hello(X) <- +first(X).")
        second = make_behaviour("+!hello(X) <- +second(X).")
        original_ask = runtime.Agent._ask_how
        original_send = runtime.Agent._call_ask_how
        await first.queue.put(message("+!hello(X)", "askHow", "first@example.com"))
        await second.queue.put(message("+!hello(X)", "askHow", "second@example.com"))

        with patch.object(first, "send") as first_send, patch.object(
            second, "send"
        ) as second_send:
            await asyncio.gather(first.run(), second.run())

        assert str(first_send.await_args.args[0].to) == "first@example.com"
        assert "+first(X)" in first_send.await_args.args[0].body
        assert str(second_send.await_args.args[0].to) == "second@example.com"
        assert "+second(X)" in second_send.await_args.args[0].body
        assert runtime.Agent._ask_how is original_ask
        assert runtime.Agent._call_ask_how is original_send

    asyncio.run(run())


def test_ask_how_rejects_bad_requests_and_logs_send_failures():
    async def run():
        behaviour = make_behaviour("+!hello(X) <- +greeted(X).")
        for invalid in (
            message("+!hello(", "askHow"),
            message("+!hello(X)", "askHow", sender=None),
            message("+!missing(X)", "askHow"),
        ):
            await behaviour.queue.put(invalid)
        await behaviour.queue.put(message("+!hello(X)", "askHow"))
        await behaviour.queue.put(message("alive"))

        with patch("spade_bdi.bdi_behaviour.logger") as logger:
            with patch.object(behaviour, "send", side_effect=OSError("offline")):
                for _ in range(5):
                    await behaviour.run()

        assert logger.warning.call_count == 3
        assert logger.error.call_count == 1
        assert behaviour.get_belief_value("alive") == ()

    asyncio.run(run())


def test_ask_how_logs_plans_without_source():
    async def run():
        behaviour = make_behaviour("+!hello(X) <- +greeted(X).")
        plan = next(iter(next(iter(behaviour.agent.bdi_agent.plans.values()))))
        del plan._spade_bdi_source
        await behaviour.queue.put(message("+!hello(X)", "askHow"))

        with patch("spade_bdi.bdi_behaviour.logger") as logger:
            with patch.object(behaviour, "send") as send:
                await behaviour.run()

        logger.error.assert_called_once()
        send.assert_not_awaited()

    asyncio.run(run())


def test_set_belief_with_python_lists_and_tuples():
    async def run():
        behaviour = make_behaviour("+items([First|_]) <- +first(First).")
        behaviour.set_belief("items", ["a", "b"])
        behaviour.set_belief("pair", 1, [2, 3])
        await asyncio.wait_for(behaviour.run(), 1)
        await asyncio.wait_for(behaviour.run(), 1)
        await asyncio.wait_for(behaviour.run(), 1)
        assert behaviour.get_belief_value("items") == ("[a, b]",)
        assert behaviour.get_belief_value("pair") == ("1", "[2, 3]")
        assert behaviour.get_belief_value("first") == ("a",)

        behaviour.remove_belief("pair", 1, [2, 3])
        await asyncio.wait_for(behaviour.run(), 1)
        assert not any(belief.startswith("pair") for belief in behaviour.get_beliefs())

    asyncio.run(run())


@pytest.mark.parametrize(
    "failing",
    [
        "?location(Where)",  # a test goal without belief
        "!undefined_goal",  # a subgoal without plan
        ".fail",  # an action that fails
    ],
)
def test_a_failed_intention_is_dropped_and_the_agent_goes_on(failing):
    async def run():
        behaviour = make_behaviour(
            f"!broken.\n!counting.\n"
            f"+!broken <- +before; {failing}; +after.\n"
            f"+!counting <- +count(1); +count(2).\n"
        )
        with patch("spade_bdi.bdi_behaviour.logger") as logger:
            for _ in range(10):
                await asyncio.wait_for(behaviour.run(), 1)

        assert logger.warning.call_count == 1
        beliefs = behaviour.get_beliefs()
        assert "before" in beliefs
        assert "after" not in beliefs
        assert behaviour.get_belief_value("count") is not None
        assert not behaviour.agent.bdi_agent.intentions

    asyncio.run(run())
