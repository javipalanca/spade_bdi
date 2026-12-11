"""Communication between BDI agents: the `.send` action and what each kind of message
(illocutionary force) does to the agent that receives it.

The agents are real `BDIAgent`s, not connected: a small "network" takes the messages
that an agent sends and puts them in the mailbox of the receiver, with the sender set
as the XMPP server would do.
"""

import asyncio

import agentspeak as asp
import agentspeak.runtime
import pytest

from spade_bdi.bdi import BDIAgent


class Network:
    def __init__(self, tmp_path):
        self.tmp_path = tmp_path
        self.agents = {}
        self.sent = []

    def add(self, name, program):
        path = self.tmp_path / f"{name}.asl"
        path.write_text(program)
        jid = f"{name}@localhost"
        agent = BDIAgent(jid, "secret", str(path))
        self.agents[jid] = agent

        async def send(msg):
            msg.sender = jid
            self.sent.append(msg)
            receiver = self.agents.get(str(msg.to))
            if receiver is not None:
                await receiver.bdi.queue.put(msg)

        agent.bdi.send = send
        return agent

    async def _run(self, cycles):
        for _ in range(cycles):
            for agent in self.agents.values():
                await agent.bdi._reason()
            await asyncio.sleep(0)

    def run(self, cycles=40):
        """Run reasoning cycles of every agent, letting the messages arrive."""
        asyncio.run(self._run(cycles))


def achieve(agent, goal):
    """Give an agent a new goal, as `!goal` would."""
    agent.bdi_agent.call(
        asp.Trigger.addition,
        asp.GoalType.achievement,
        asp.Literal(goal),
        agentspeak.runtime.Intention(),
    )


def plans(agent):
    return [plan for group in agent.bdi_agent.plans.values() for plan in group]


def believes(agent, name):
    return any(belief.split("(")[0] == name for belief in agent.bdi.get_beliefs())


def busy(agent):
    return any(agent.bdi_agent.intentions)


@pytest.fixture
def network(tmp_path):
    return Network(tmp_path)


def test_tell_adds_a_belief_annotated_with_the_sender(network):
    network.add(
        "alice", '!inform.\n+!inform <- .send("bob@localhost", tell, price(10)).\n'
    )
    bob = network.add("bob", "")

    network.run()

    assert "price(10)[source(alice@localhost)]" in bob.bdi.get_beliefs(source=True)
    [msg] = network.sent
    assert str(msg.to) == "bob@localhost"
    assert msg.get_metadata("performative") == "BDI"
    assert msg.get_metadata("ilf_type") == "tell"
    assert msg.body == "price(10)"


def test_untell_removes_the_belief(network):
    alice = network.add(
        "alice",
        '!inform.\n+!inform <- .send("bob@localhost", tell, price(10)).\n'
        '+!retract <- .send("bob@localhost", untell, price(10)).\n',
    )
    bob = network.add("bob", "")
    network.run()
    assert believes(bob, "price")

    achieve(alice, "retract")
    network.run()

    assert not believes(bob, "price")


def test_send_to_several_agents(network):
    network.add(
        "alice",
        "!inform.\n"
        '+!inform <- .send(["bob@localhost", "carol@localhost"], tell, meeting(monday)).\n',
    )
    bob = network.add("bob", "")
    carol = network.add("carol", "")

    network.run()

    for agent in (bob, carol):
        assert "meeting(monday)[source(alice@localhost)]" in agent.bdi.get_beliefs(
            source=True
        )
    assert sorted(str(m.to) for m in network.sent) == [
        "bob@localhost",
        "carol@localhost",
    ]


def test_the_content_carries_the_values_of_the_variables(network):
    network.add(
        "alice",
        "stock(apples, 3).\n!inform.\n"
        '+!inform : stock(Item, N) <- .send("bob@localhost", tell, offer(Item, N)).\n',
    )
    bob = network.add("bob", "")

    network.run()

    assert bob.bdi.get_belief_value("offer") == ("apples", "3")


def test_achieve_runs_a_plan_of_the_receiver(network):
    network.add(
        "alice", '!ask.\n+!ask <- .send("bob@localhost", achieve, greet("Ana")).\n'
    )
    bob = network.add("bob", "+!greet(Name) <- +greeted(Name).\n")

    network.run()

    assert bob.bdi.get_belief_value("greeted") == ("Ana",)


def test_unachieve_drops_the_goal_of_the_receiver(network):
    alice = network.add(
        "alice", '+!cancel <- .send("bob@localhost", unachieve, work).\n'
    )
    bob = network.add("bob", "!work.\n+!work <- .wait(100000); +done.\n")
    network.run(5)
    assert busy(bob)  # working on !work

    achieve(alice, "cancel")
    network.run(10)

    assert not busy(bob)
    assert not believes(bob, "done")


def test_tell_how_teaches_a_plan_and_untell_how_forgets_it(network):
    alice = network.add(
        "alice",
        "!teach.\n"
        '+!teach <- .send("bob@localhost", tellHow, "@wave_plan +!wave <- +waved.").\n'
        '+!forget <- .send("bob@localhost", untellHow, "@wave_plan").\n',
    )
    bob = network.add("bob", "")

    network.run()
    assert len(plans(bob)) == 1

    # bob can use the plan it was told
    achieve(bob, "wave")
    network.run(5)
    assert believes(bob, "waved")

    achieve(alice, "forget")
    network.run()
    assert plans(bob) == []


def test_the_kind_of_message_must_be_an_atom(network):
    alice = network.add(
        "alice", '!inform.\n+!inform <- .send("bob@localhost", "tell", price(1)).\n'
    )
    bob = network.add("bob", "")

    network.run(5)

    # the action fails: nothing is sent and the agent drops the intention and goes on
    assert network.sent == []
    assert not busy(alice)
    assert not believes(bob, "price")


def test_print_beliefs(network, capsys):
    network.add(
        "alice", '!inform.\n+!inform <- .send("bob@localhost", tell, colour(red)).\n'
    )
    bob = network.add("bob", 'name("Ana").\n')
    network.run()

    bob.bdi.print_beliefs()
    assert sorted(capsys.readouterr().out.splitlines()) == ["colour(red)", "name(Ana)"]

    bob.bdi.print_beliefs(source=True)
    assert "colour(red)[source(alice@localhost)]" in capsys.readouterr().out
