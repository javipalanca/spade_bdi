import asyncio
from unittest.mock import patch

import pytest

from spade_bdi.bdi import AslProgramError, BDIAgent

PROGRAM = """count(0).
!start.
+!start : count(X) & X < 3 <- -+count(X+1); !start.
+!start <- +done.
"""


@pytest.fixture
def asl(tmp_path):
    path = tmp_path / "counter.asl"
    path.write_text(PROGRAM)
    return path


@pytest.fixture
def agent(asl):
    return BDIAgent("stepped@localhost", "secret", str(asl))


def beliefs(agent):
    return sorted(str(b) for group in agent.bdi_agent.beliefs.values() for b in group)


def test_step_only_while_paused(agent):
    with pytest.raises(RuntimeError, match="Pause"):
        asyncio.run(agent.step_bdi())


def test_step_by_step(agent):
    agent.pause_bdi()
    ran = [asyncio.run(agent.step_bdi()) for _ in range(30)]
    assert ran[0] is True
    assert ran[-1] is False  # nothing left to do
    assert "done" in beliefs(agent)
    assert agent.bdi_agent.cycles == ran.count(True)
    assert agent.bdi_enabled is False


def test_one_step_at_a_time(agent):
    agent.pause_bdi()
    asyncio.run(agent.step_bdi())
    asyncio.run(agent.step_bdi())
    assert "done" not in beliefs(agent)


def test_reload_keeps_the_beliefs(agent, asl):
    agent.pause_bdi()
    for _ in range(30):
        asyncio.run(agent.step_bdi())
    asl.write_text(
        PROGRAM.replace("+done", "+finished") + "colour(blue).\ncount(100).\n"
    )

    agent.reload_asl()

    # the agent keeps count(3) and done; colour/1 is new, so it is added
    assert beliefs(agent) == ["colour(blue)", "count(3)", "done"]
    assert agent.bdi_enabled is False  # still paused
    assert "+finished" in agent.asl_source
    for _ in range(30):
        asyncio.run(agent.step_bdi())
    # the initial goal ran again, with the new plans
    assert "finished" in beliefs(agent)


def test_reload_from_the_program(agent, asl):
    agent.pause_bdi()
    for _ in range(30):
        asyncio.run(agent.step_bdi())
    agent.reload_asl(keep_beliefs=False)
    assert beliefs(agent) == ["count(0)"]


def test_a_program_with_errors_changes_nothing(agent, asl):
    program = agent.bdi_agent
    asl.write_text(PROGRAM + '+!broken <- .print("x"\n')

    with pytest.raises(AslProgramError) as error:
        agent.reload_asl()

    assert agent.bdi_agent is program
    assert agent.asl_source == PROGRAM
    problems = error.value.problems
    assert problems and problems[0]["line"] == 5 and problems[0]["level"] == "error"
    assert "line 5" in str(error.value)


def test_the_constructor_still_rejects_a_program_with_errors(tmp_path):
    path = tmp_path / "bad.asl"
    path.write_text("+!go <- .print(\n")
    with pytest.raises(AslProgramError):
        BDIAgent("bad@localhost", "secret", str(path))


def test_reload_without_a_program(tmp_path):
    agent = BDIAgent("none@localhost", "secret", str(tmp_path / "missing.asl"))
    with pytest.raises(RuntimeError):
        agent.reload_asl()


def test_api(agent, asl):
    pytest.importorskip("spade.web.extensions", reason="SPADE without web extensions")
    from aiohttp.test_utils import TestClient, TestServer

    async def main():
        agent.web.setup_routes()
        client = TestClient(TestServer(agent.web.app))
        await client.start_server()
        try:
            with patch("spade_bdi.web.require_alive"):
                response = await client.post("/spade/api/bdi/step", json={})
                assert response.status == 409  # not paused

                await client.post("/spade/api/bdi/pause", json={})
                response = await client.post("/spade/api/bdi/step", json={})
                assert response.status == 200
                assert await response.json() == {"ran": True, "cycles": 1}
                kinds = [e.kind for e in agent.events.list(kinds=["bdi.step"])]
                assert kinds == ["bdi.step"]

                asl.write_text(PROGRAM + "+!x <- .print(\n")
                response = await client.post("/spade/api/bdi/reload", json={})
                assert response.status == 422
                data = await response.json()
                assert data["problems"][0]["line"] == 5
                assert data["source"].endswith("+!x <- .print(\n")

                asl.write_text(PROGRAM)
                response = await client.post(
                    "/spade/api/bdi/reload", json={"keep_beliefs": False}
                )
                assert response.status == 200
                assert (await response.json())["keep_beliefs"] is False
                loaded = agent.events.list(kinds=["bdi.asl.loaded"])[-1]
                assert loaded.data["reloaded"] is True

                response = await client.post(
                    "/spade/api/bdi/reload", json={"keep_beliefs": "yes"}
                )
                assert response.status == 400
        finally:
            await client.close()

    asyncio.run(main())
