import asyncio
from unittest.mock import patch

import pytest

pytest.importorskip("spade.web.extensions", reason="SPADE without web extensions")

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from spade_bdi.bdi import BDIAgent  # noqa: E402
from spade_bdi.web import BDIWebExtension, bdi_info  # noqa: E402

PROGRAM = """// a counter
count(0).
!start.
+!start : count(X) & X < 2 <- .print("count", X); -+count(X+1); !start.
+!start <- .print("done").
@greet +!greet(Name) <- .print("hello", Name); +greeted(Name).
"""

JSON = {"Content-Type": "application/json"}


@pytest.fixture
def agent(tmp_path):
    asl = tmp_path / "counter.asl"
    asl.write_text(PROGRAM)
    return BDIAgent("inspected@localhost", "secret", str(asl))


def run(agent, steps=100):
    for _ in range(steps):
        if not agent.bdi_agent.step():
            break


def with_client(agent, test):
    """Runs ``test(client)`` with the web interface of the agent (not connected)."""

    async def main():
        agent.web.setup_routes()
        client = TestClient(TestServer(agent.web.app))
        await client.start_server()
        try:
            with patch("spade_bdi.web.require_alive"):
                await test(client)
        finally:
            await client.close()

    asyncio.run(main())


def test_the_agent_has_the_inspector(agent):
    extension = agent.web.dashboard.extensions["bdi"]
    assert isinstance(extension, BDIWebExtension)
    assert extension.agent is agent
    described = extension.describe()
    assert described["url"] == "/spade/ext/bdi/"
    assert described["module"].startswith("/spade/ext/bdi/static/bdi.js?v=")


def test_mental_state(agent):
    run(agent)
    info = bdi_info(agent)

    assert info["enabled"] is True and info["traced"] is True
    assert [b["text"] for b in info["beliefs"]] == ["count(2)"]
    assert info["intentions"] == []
    plans = info["plans"]
    assert [(p["id"], p["event"], p["line"], p["uses"]) for p in plans] == [
        (1, "+!start", 4, 2),
        (2, "+!start", 5, 1),
        (3, "+!greet(Name)", 6, 0),
    ]
    assert plans[0]["context"] == "(count(X) & (X < 2))"
    assert plans[2]["label"] == "greet"
    assert plans[2]["source"].startswith("@greet")
    assert ".print" in info["actions"]
    assert info["counts"]["bdi.intention.finished"] == 3
    assert info["cycles"] > 0


def test_intentions_show_where_they_are(agent):
    info = bdi_info(agent)
    [stack] = info["intentions"]
    [frame] = stack["frames"]
    assert frame["event"] == "+!start" and frame["plan"]["id"] == 1

    agent.bdi_agent.step()
    agent.bdi_agent.step()
    frame = bdi_info(agent)["intentions"][0]["frames"][0]
    assert frame["line"] == 4
    assert frame["code"].startswith("+!start")


def test_api(agent):
    async def test(client):
        response = await client.get("/spade/ext/bdi/")
        assert response.status == 200
        assert "/spade/ext/bdi/static/bdi.js" in await response.text()

        response = await client.get("/spade/ext/bdi/static/bdi.js")
        assert response.status == 200

        data = await (await client.get("/spade/api/bdi")).json()
        assert data["asl"]["file"].endswith("counter.asl")

        source = await (await client.get("/spade/api/bdi/source")).json()
        assert source["source"] == PROGRAM

        response = await client.post(
            "/spade/api/bdi/beliefs", json={"belief": "price(apple, 3)."}
        )
        assert response.status == 200
        beliefs = {b["text"]: b for b in bdi_info(agent)["beliefs"]}
        assert beliefs["price(apple, 3)"]["source"] == "percept"

        response = await client.post(
            "/spade/api/bdi/beliefs/remove", json={"belief": "price(apple, 3)"}
        )
        assert response.status == 200
        assert "price(apple, 3)" not in {b["text"] for b in bdi_info(agent)["beliefs"]}

        response = await client.post(
            "/spade/api/bdi/beliefs/remove", json={"belief": "nothing"}
        )
        assert response.status == 404

        response = await client.post(
            "/spade/api/bdi/goals", json={"goal": "!greet(bob)"}
        )
        assert response.status == 200
        run(agent)
        assert "greeted(bob)" in {b["text"] for b in bdi_info(agent)["beliefs"]}

        response = await client.post("/spade/api/bdi/goals", json={"goal": "fly"})
        assert response.status == 409
        assert "no applicable plan" in (await response.json())["error"]

        for invalid in ({"goal": ""}, {"goal": "greet(X)"}, {"goal": "a(("}):
            response = await client.post("/spade/api/bdi/goals", json=invalid)
            assert response.status == 400, invalid

        response = await client.post("/spade/api/bdi/pause", json={})
        assert (await response.json()) == {"enabled": False}
        assert agent.bdi_enabled is False
        response = await client.post("/spade/api/bdi/resume", json={})
        assert (await response.json()) == {"enabled": True}

        # the actions are JSON requests of the same site
        response = await client.post("/spade/api/bdi/pause", data="x")
        assert response.status == 415

    with_client(agent, test)


def test_the_events_are_described_for_the_pages(agent):
    kinds = {e.kind for e in agent.events.list()}
    assert {"bdi.asl.loaded", "bdi.state"} <= kinds


def test_an_intention_waiting_shows_for_what(tmp_path):
    asl = tmp_path / "waiting.asl"
    asl.write_text(
        '!sleep.\n!listen.\n+!sleep <- .wait(60000).\n+!listen <- .wait("+ready").\n'
    )
    agent = BDIAgent("waiting@localhost", "secret", str(asl))
    run(agent)

    waits = [s["frames"][-1]["waiting"] for s in bdi_info(agent)["intentions"]]

    timed = [w for w in waits if "seconds" in w]
    assert len(timed) == 1 and 0 < timed[0]["seconds"] <= 60
    assert [w["event"] for w in waits if "event" in w] == ["+ready"]


def test_reload_when_the_file_is_gone(agent, tmp_path):
    async def test(client):
        (tmp_path / "counter.asl").unlink()
        response = await client.post("/spade/api/bdi/reload", json={})
        assert response.status == 409
        # the agent keeps the program it had
        assert "count" in str(agent.bdi_agent.beliefs)

    with_client(agent, test)
