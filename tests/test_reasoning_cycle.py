"""Reasoning cycle robustness, idle behaviour and belief updates."""

import asyncio
import time
from collections import deque
from types import SimpleNamespace

import agentspeak as asp
import pytest
from agentspeak import runtime, stdlib
from spade.message import Message

from spade_bdi.bdi import _record_plan_sources
from spade_bdi.bdi_behaviour import BDIBehaviour


def make_behaviour(asl="", actions=None):
    env = runtime.Environment()
    ast_agent, bdi_agent = env._build_agent(
        asp.StringSource("<test>", asl),
        actions or asp.Actions(stdlib.actions),
        name="test",
    )
    _record_plan_sources(bdi_agent, ast_agent)
    behaviour = BDIBehaviour()
    behaviour.agent = SimpleNamespace(
        bdi_enabled=True, bdi_agent=bdi_agent, bdi_intention_buffer=deque()
    )
    behaviour.queue = asyncio.Queue()
    return behaviour


async def settle(behaviour, cycles=200):
    """Run reasoning cycles until there is nothing left to do."""
    is_idle = getattr(behaviour, "is_idle", None)
    for _ in range(cycles):
        if is_idle is not None and is_idle():
            return
        await behaviour.run()
    if is_idle is not None:
        raise AssertionError("the agent never became idle")


def beliefs(behaviour, functor, arity):
    return sorted(
        str(b).split("[")[0]
        for b in behaviour.agent.bdi_agent.beliefs[(functor, arity)]
    )


def apply_buffer(behaviour):
    """Apply the queued belief events like the cycle does; return how many there were."""
    buffer = behaviour.agent.bdi_intention_buffer
    count = len(buffer)
    for trigger, goal_type, term, intention in list(buffer):
        behaviour.agent.bdi_agent.call(trigger, goal_type, term, intention)
    buffer.clear()
    return count


# --- 1. plan failures must not stop the reasoning cycle ----------------------------------


def test_failed_test_goal_drops_only_that_intention():
    async def run():
        behaviour = make_behaviour("""
            !broken.
            !healthy.
            +!broken <- ?missing(X); +never.
            +!healthy <- +done.
            """)
        await settle(behaviour)
        assert beliefs(behaviour, "done", 0) == ["done"]
        assert beliefs(behaviour, "never", 0) == []

    asyncio.run(run())


def test_crashing_custom_action_drops_only_that_intention():
    actions = asp.Actions(stdlib.actions)

    @actions.add(".boom", 0)
    def _boom(agent, term, intention):
        raise KeyError("bug in a custom action")
        yield

    async def run():
        behaviour = make_behaviour(
            """
            !crash.
            !healthy.
            +!crash <- .boom; +never.
            +!healthy <- +done.
            """,
            actions,
        )
        await settle(behaviour)
        assert beliefs(behaviour, "done", 0) == ["done"]
        assert beliefs(behaviour, "never", 0) == []

    asyncio.run(run())


def test_agent_keeps_reasoning_after_a_failure():
    async def run():
        behaviour = make_behaviour("+!fail <- ?missing(X). +ping(N) <- +pong(N).")
        behaviour.agent.bdi_intention_buffer.append(
            (
                asp.Trigger.addition,
                asp.GoalType.achievement,
                asp.Literal("fail"),
                runtime.Intention(),
            )
        )
        await settle(behaviour)
        behaviour.set_belief("ping", 1)
        await settle(behaviour)
        assert beliefs(behaviour, "pong", 1) == ["pong(1)"]

    asyncio.run(run())


def test_buffered_event_without_plan_is_dropped_not_retried():
    async def run():
        behaviour = make_behaviour("+b(N) <- +seen(N).")
        buffer = behaviour.agent.bdi_intention_buffer
        buffer.append(
            (
                asp.Trigger.addition,
                asp.GoalType.achievement,
                asp.Literal("no_plan_for_this"),
                runtime.Intention(),
            )
        )
        behaviour.set_belief("b", 1)
        await settle(behaviour)
        assert not buffer
        assert beliefs(behaviour, "seen", 1) == ["seen(1)"]

    asyncio.run(run())


# --- 2. an idle agent must not spin --------------------------------------------------------


def count_steps(behaviour):
    counter = {"steps": 0}
    step = behaviour.agent.bdi_agent.step

    def counting_step():
        counter["steps"] += 1
        return step()

    behaviour.agent.bdi_agent.step = counting_step
    return counter


def test_idle_cycle_sleeps_instead_of_spinning():
    async def run():
        behaviour = make_behaviour("!start. +!start <- +ready.")
        await settle(behaviour)
        counter = count_steps(behaviour)
        end = time.monotonic() + 0.3
        while time.monotonic() < end:
            await behaviour.run()
        assert counter["steps"] <= 10  # it used to be tens of thousands

    asyncio.run(run())


@pytest.mark.parametrize("event", ["set_belief", "remove_belief", "message", "wake"])
def test_events_wake_up_an_idle_cycle_immediately(event):
    async def run():
        behaviour = make_behaviour("+b(N) <- true.")
        behaviour.IDLE_MAX_SLEEP = 5  # make a missed wake-up obvious
        await settle(behaviour)
        sleeper = asyncio.ensure_future(behaviour.run())
        await asyncio.sleep(0.02)
        assert not sleeper.done()  # it is sleeping
        started = time.monotonic()
        if event == "set_belief":
            behaviour.set_belief("b", 1)
        elif event == "remove_belief":
            behaviour.remove_belief("b", 1)
        elif event == "message":
            msg = Message(
                sender="a@localhost",
                body="b(2)",
                metadata={"performative": "BDI", "ilf_type": "tell"},
            )
            await behaviour.enqueue(msg)
        else:
            behaviour.wake()
        await asyncio.wait_for(sleeper, 1)
        assert time.monotonic() - started < 0.1

    asyncio.run(run())


def test_wait_deadlines_are_honoured_while_idle():
    async def run():
        behaviour = make_behaviour("!w. +!w <- .wait(300); +done.")
        behaviour.IDLE_MAX_SLEEP = 5  # the deadline, not the max sleep, must wake it up
        counter = count_steps(behaviour)
        started = time.monotonic()
        while not beliefs(behaviour, "done", 0):
            await behaviour.run()
            assert time.monotonic() - started < 2
        elapsed = time.monotonic() - started
        assert 0.25 <= elapsed < 0.6
        assert counter["steps"] <= 20

    asyncio.run(run())


def test_paused_agent_is_not_idle_spinning():
    async def run():
        behaviour = make_behaviour("")
        behaviour.agent.bdi_enabled = False
        started = time.monotonic()
        await behaviour.run()
        assert time.monotonic() - started >= 0.09

    asyncio.run(run())


# --- 3. set_belief: single-valued updates, linear number of events ------------------------


def test_set_belief_twice_before_a_cycle_keeps_only_the_last_value():
    behaviour = make_behaviour()
    behaviour.set_belief("health", 100)
    apply_buffer(behaviour)
    behaviour.set_belief("health", 90)
    behaviour.set_belief("health", 80)
    apply_buffer(behaviour)
    assert beliefs(behaviour, "health", 1) == ["health(80)"]


def test_set_belief_events_grow_linearly():
    behaviour = make_behaviour()
    for value in range(20):
        behaviour.set_belief("position", value)
    first = apply_buffer(behaviour)
    for value in range(20, 40):
        behaviour.set_belief("position", value)
    second = apply_buffer(behaviour)
    assert first <= 2 * 20
    assert second <= 2 * 20 + 1  # it used to be 20 * 21 = 420
    assert beliefs(behaviour, "position", 1) == ["position(39)"]


def test_set_belief_with_the_current_value_generates_no_event():
    behaviour = make_behaviour()
    behaviour.set_belief("ammo", 50)
    apply_buffer(behaviour)
    behaviour.set_belief("ammo", 50)
    assert apply_buffer(behaviour) == 0


def test_set_belief_still_fires_a_plan_for_every_update():
    async def run():
        behaviour = make_behaviour("+health(H) <- +seen(H).")
        behaviour.set_belief("health", 90)
        behaviour.set_belief("health", 80)
        await settle(behaviour)
        assert beliefs(behaviour, "seen", 1) == ["seen(80)", "seen(90)"]
        assert beliefs(behaviour, "health", 1) == ["health(80)"]

    asyncio.run(run())


# --- 3b. add_belief and update_belief: +name(...) and -+name(...) --------------------------


def test_add_belief_keeps_the_other_values():
    behaviour = make_behaviour()
    behaviour.add_belief("enemy", 1)
    behaviour.add_belief("enemy", 2)
    apply_buffer(behaviour)
    behaviour.add_belief("enemy", 3)
    apply_buffer(behaviour)
    assert beliefs(behaviour, "enemy", 1) == ["enemy(1)", "enemy(2)", "enemy(3)"]


def test_add_belief_of_a_belief_it_has_generates_no_event():
    behaviour = make_behaviour()
    behaviour.add_belief("enemy", 1)
    apply_buffer(behaviour)
    behaviour.add_belief("enemy", 1)
    assert apply_buffer(behaviour) == 0


def test_add_belief_fires_a_plan_for_each_new_value():
    async def run():
        behaviour = make_behaviour("+enemy(Id) <- +seen(Id).")
        behaviour.add_belief("enemy", 1)
        behaviour.add_belief("enemy", 2)
        await settle(behaviour)
        assert beliefs(behaviour, "seen", 1) == ["seen(1)", "seen(2)"]

    asyncio.run(run())


def test_add_belief_keeps_beliefs_with_another_number_of_arguments():
    behaviour = make_behaviour()
    behaviour.add_belief("car", "blue")
    behaviour.add_belief("car", "blue", "big")
    apply_buffer(behaviour)
    assert beliefs(behaviour, "car", 1) == ["car(blue)"]
    assert beliefs(behaviour, "car", 2) == ["car(blue, big)"]


def test_update_belief_replaces_every_value():
    behaviour = make_behaviour()
    behaviour.add_belief("health", 100)
    behaviour.add_belief("health", 90)
    apply_buffer(behaviour)
    behaviour.update_belief("health", 80)
    apply_buffer(behaviour)
    assert beliefs(behaviour, "health", 1) == ["health(80)"]


def test_update_belief_with_a_key_replaces_only_that_element():
    behaviour = make_behaviour()
    behaviour.set_beliefs("enemy", [(1, 10.0), (2, 20.0), (3, 30.0)])
    apply_buffer(behaviour)
    behaviour.update_belief("enemy", 2, 5.0, key=1)
    assert apply_buffer(behaviour) == 2  # -enemy(2, 20) and +enemy(2, 5)
    assert beliefs(behaviour, "enemy", 2) == ["enemy(1, 10)", "enemy(2, 5)", "enemy(3, 30)"]
    behaviour.update_belief("enemy", 4, 1.0, key=1)  # a new element: added
    apply_buffer(behaviour)
    assert len(beliefs(behaviour, "enemy", 2)) == 4


def test_update_belief_with_the_current_value_generates_no_event():
    behaviour = make_behaviour()
    behaviour.set_beliefs("enemy", [(1, 10.0), (2, 20.0)])
    apply_buffer(behaviour)
    behaviour.update_belief("enemy", 2, 20.0, key=1)
    assert apply_buffer(behaviour) == 0


def test_update_belief_rejects_a_key_longer_than_the_arguments():
    behaviour = make_behaviour()
    with pytest.raises(ValueError):
        behaviour.update_belief("enemy", 1, key=2)
    with pytest.raises(ValueError):
        behaviour.update_belief("enemy", 1, key=-1)


def test_set_belief_is_update_belief():
    behaviour = make_behaviour()
    behaviour.add_belief("type", "inc")
    behaviour.add_belief("type", "dec")
    apply_buffer(behaviour)
    behaviour.set_belief("type", "inc")
    apply_buffer(behaviour)
    assert beliefs(behaviour, "type", 1) == ["type(inc)"]


# --- 4. set_beliefs: replace a multi-valued percept at once --------------------------------


def test_set_beliefs_replaces_the_whole_set():
    behaviour = make_behaviour()
    behaviour.set_beliefs("enemy", [(i, 10.0) for i in range(20)])
    assert apply_buffer(behaviour) == 20
    assert len(beliefs(behaviour, "enemy", 2)) == 20

    behaviour.set_beliefs("enemy", [(i, 11.0) for i in range(20)])
    assert apply_buffer(behaviour) == 40  # 20 removals + 20 additions

    behaviour.set_beliefs("enemy", [(i, 11.0) for i in range(20)])
    assert apply_buffer(behaviour) == 0  # unchanged

    behaviour.set_beliefs("enemy", [(0, 11.0), (99, 1.0)])
    assert apply_buffer(behaviour) == 20  # 19 removals + 1 addition
    assert beliefs(behaviour, "enemy", 2) == ["enemy(0, 11)", "enemy(99, 1)"]


def test_set_beliefs_with_no_values_clears_them():
    behaviour = make_behaviour()
    behaviour.set_beliefs("enemy", [(1, "a"), (2, "b")])
    behaviour.set_belief("enemy", 9)  # another arity, also cleared
    apply_buffer(behaviour)
    behaviour.set_beliefs("enemy", [])
    apply_buffer(behaviour)
    assert beliefs(behaviour, "enemy", 2) == []
    assert beliefs(behaviour, "enemy", 1) == []


def test_set_beliefs_fires_plans_for_new_values_only():
    async def run():
        behaviour = make_behaviour("+enemy(Id) <- +seen(Id).")
        behaviour.set_beliefs("enemy", [(1,), (2,)])
        await settle(behaviour)
        behaviour.set_beliefs("enemy", [(2,), (3,)])
        await settle(behaviour)
        assert beliefs(behaviour, "seen", 1) == ["seen(1)", "seen(2)", "seen(3)"]
        assert beliefs(behaviour, "enemy", 1) == ["enemy(2)", "enemy(3)"]

    asyncio.run(run())


def test_set_beliefs_wakes_up_an_idle_cycle():
    async def run():
        behaviour = make_behaviour()
        behaviour.IDLE_MAX_SLEEP = 5
        await settle(behaviour)
        sleeper = asyncio.ensure_future(behaviour.run())
        await asyncio.sleep(0.02)
        started = time.monotonic()
        behaviour.set_beliefs("enemy", [(1,)])
        await asyncio.wait_for(sleeper, 1)
        assert time.monotonic() - started < 0.1

    asyncio.run(run())


def test_a_goal_goes_on_while_a_belief_holds():
    """The pattern of the docs: an event starts it, a goal keeps it while the belief holds."""

    async def run():
        behaviour = make_behaviour(
            """
            shots(0).
            +enemy(Id) : not attacking <- !engage.
            +!engage : attacking.
            +!engage <- +attacking; !attack.
            +!attack : enemy(Id) & shots(N) <- -+shots(N + 1); .wait(5); !attack.
            +!attack <- -attacking.
            """
        )
        intentions = behaviour.agent.bdi_agent.intentions
        behaviour.set_beliefs("enemy", [(i,) for i in range(10)])  # 10 at once, then still
        peak, shots = 0, 0
        for _ in range(150):
            await behaviour.run()
            await asyncio.sleep(0.002)
            attacks = sum(
                1 for stack in intentions if any(str(f.head_term) == "attack" for f in stack)
            )
            peak = max(peak, attacks)
            for belief in beliefs(behaviour, "shots", 1):  # none between -shots and +shots
                shots = max(shots, int(belief[6:-1]))
        assert shots > 3  # it kept attacking with no new event
        assert peak == 1  # a single attack, not one per enemy
        behaviour.set_beliefs("enemy", [])
        # Not settle(): the agent is idle while the loop waits in .wait(5), before it sees
        # that there is no enemy. Wait (bounded) until the attack ends.
        loop = asyncio.get_running_loop()
        deadline = loop.time() + 5
        while intentions and loop.time() < deadline:
            await behaviour.run()
            await asyncio.sleep(0.005)
        assert beliefs(behaviour, "attacking", 0) == []
        assert len(intentions) == 0

    asyncio.run(run())
