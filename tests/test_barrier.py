"""BDI agents started together at a barrier (SPADE 4.3 or later)."""

import asyncio
from unittest.mock import AsyncMock, Mock, patch

import pytest
import spade

from spade_bdi.bdi import BDIAgent

if not hasattr(spade, "Barrier"):  # pragma: no cover
    pytest.skip("SPADE without barriers", allow_module_level=True)

PROGRAM = "!hello.\n+!hello <- +said_hello.\n"


def offline(agent):
    """The agent starts without connecting to an XMPP server."""
    agent._async_connect = AsyncMock()
    agent._async_register = AsyncMock()
    agent.stream = Mock()
    return agent


def make(tmp_path, name):
    path = tmp_path / f"{name}.asl"
    path.write_text(PROGRAM)
    return offline(BDIAgent(f"{name}@localhost", "secret", str(path)))


def said_hello(agent):
    return ("said_hello", 0) in agent.bdi_agent.beliefs and bool(
        agent.bdi_agent.beliefs[("said_hello", 0)]
    )


@pytest.fixture(autouse=True)
def no_presence():
    """The presences that tell the barrier are not sent (no server)."""
    with patch("spade.barrier._Participant.send"):
        yield


async def eventually(condition, timeout=2.0):
    for _ in range(int(timeout / 0.01)):
        if condition():
            return True
        await asyncio.sleep(0.01)
    return False


def test_the_agent_does_not_reason_until_everybody_is_there(tmp_path):
    async def scenario():
        alice, bob = make(tmp_path, "alice"), make(tmp_path, "bob")
        barrier = spade.Barrier("market", [alice.jid, bob.jid])

        await alice.start(barrier=barrier)
        await asyncio.sleep(0.2)
        assert alice.waiting_at_barrier
        assert not said_hello(alice)  # its initial goal waits

        await bob.start(barrier=barrier)
        assert await eventually(lambda: said_hello(alice) and said_hello(bob))
        assert not alice.waiting_at_barrier
        await alice.stop()
        await bob.stop()

    asyncio.run(scenario())


def test_start_agents_with_a_barrier(tmp_path):
    async def scenario():
        agents = [make(tmp_path, name) for name in ("alice", "bob", "carol")]

        await spade.start_agents(agents, barrier=True)

        assert await eventually(lambda: all(said_hello(a) for a in agents))
        for agent in agents:
            await agent.stop()

    asyncio.run(scenario())
