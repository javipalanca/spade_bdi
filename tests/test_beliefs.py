"""The Python API to read and change the beliefs of an agent."""

import asyncio

import pytest

from spade_bdi.bdi_behaviour import BeliefNotInitiated
from test_bdi_messages import message
from test_reasoning_cycle import make_behaviour, settle


def run(coro):
    return asyncio.run(coro)


def test_get_belief_with_and_without_its_source():
    async def scenario():
        behaviour = make_behaviour()
        await behaviour.queue.put(message("price(10)", sender="alice@localhost"))
        await settle(behaviour)
        return behaviour

    behaviour = run(scenario())

    assert behaviour.get_belief("price") == "price(10)"
    assert (
        behaviour.get_belief("price", source=True)
        == "price(10)[source(alice@localhost)]"
    )
    assert behaviour.get_belief("unknown") is None


def test_a_belief_without_arguments():
    async def scenario():
        behaviour = make_behaviour()
        await behaviour.queue.put(message("raining", sender="alice@localhost"))
        await settle(behaviour)
        return behaviour

    behaviour = run(scenario())

    assert behaviour.get_belief("raining") == "raining"
    assert behaviour.get_belief_value("raining") == ()
    assert behaviour.get_beliefs() == ["raining"]


def test_after_removing_every_belief_of_a_name_it_is_not_initiated():
    async def scenario():
        behaviour = make_behaviour("door(open).")
        behaviour.remove_belief("door", "open")
        await settle(behaviour)
        return behaviour

    behaviour = run(scenario())

    with pytest.raises(BeliefNotInitiated):
        behaviour.get_belief("door")
    with pytest.raises(BeliefNotInitiated):
        behaviour.get_belief_value("door")
    assert behaviour.get_beliefs() == []


def test_remove_a_belief_told_by_another_agent():
    async def scenario():
        behaviour = make_behaviour()
        await behaviour.queue.put(message("price(10)", sender="alice@localhost"))
        await settle(behaviour)
        behaviour.remove_belief("price", 10)
        await settle(behaviour)
        return behaviour

    behaviour = run(scenario())

    assert behaviour.get_beliefs() == []


def test_remove_only_the_belief_with_those_arguments():
    async def scenario():
        behaviour = make_behaviour("seen(1). seen(2).")
        behaviour.remove_belief("seen", 1)
        behaviour.remove_belief("seen", 3)  # there is no such belief: nothing happens
        await settle(behaviour)
        return behaviour

    behaviour = run(scenario())

    assert behaviour.get_belief_value("seen") == ("2",)


def test_set_beliefs_with_single_values():
    async def scenario():
        behaviour = make_behaviour()
        behaviour.set_beliefs("colour", ["red", "green"])
        await settle(behaviour)
        return behaviour

    behaviour = run(scenario())

    values = sorted(
        str(b).split("[")[0] for b in behaviour.agent.bdi_agent.beliefs[("colour", 1)]
    )
    assert values == ["colour(green)", "colour(red)"]


def test_set_beliefs_right_after_removing_one_of_them():
    """The removal is still queued when set_beliefs runs: the belief must come back."""

    async def scenario():
        behaviour = make_behaviour("seen(1). seen(2).")
        behaviour.remove_belief("seen", 1)
        behaviour.set_beliefs("seen", [1, 2])
        await settle(behaviour)
        return behaviour

    behaviour = run(scenario())

    values = sorted(
        str(b).split("[")[0] for b in behaviour.agent.bdi_agent.beliefs[("seen", 1)]
    )
    assert values == ["seen(1)", "seen(2)"]


def test_a_message_with_a_body_that_is_not_text_is_rejected():
    async def scenario():
        behaviour = make_behaviour()
        bad = message("price(1)")
        bad.body = None
        await behaviour.queue.put(bad)
        await behaviour.queue.put(message("price(2)"))
        await settle(behaviour)
        return behaviour

    behaviour = run(scenario())

    # the bad message changes nothing and the next one is still understood
    assert behaviour.get_belief("price") == "price(2)"


@pytest.mark.parametrize(
    "plan",
    [
        "this is not a plan",  # not AgentSpeak
        "",
    ],
)
def test_a_bad_plan_told_by_another_agent_is_rejected(plan):
    async def scenario():
        behaviour = make_behaviour("+!go <- +went.")
        await behaviour.queue.put(message(plan, ilf_type="tellHow"))
        await behaviour.queue.put(message("go", ilf_type="achieve"))
        await settle(behaviour)
        return behaviour

    behaviour = run(scenario())

    # the agent keeps only its own plan and goes on reasoning
    plans = [p for group in behaviour.agent.bdi_agent.plans.values() for p in group]
    assert len(plans) == 1
    assert behaviour.get_belief("went") == "went"


def test_ask_how_for_a_belief_plan():
    """`askHow` of `+price(X)` gets the plans that react to new `price` beliefs."""

    async def scenario():
        behaviour = make_behaviour("+price(X) <- +seen(X).\n+!other <- true.")
        sent = []

        async def send(msg):
            sent.append(msg)

        behaviour.send = send
        await behaviour.queue.put(
            message("+price(_)", ilf_type="askHow", sender="alice@localhost")
        )
        await settle(behaviour)
        return sent

    sent = run(scenario())

    assert [" ".join(m.body.split()) for m in sent] == ["+price(X) <- +seen(X)."]
    assert sent[0].get_metadata("ilf_type") == "tellHow"
    assert str(sent[0].to) == "alice@localhost"
