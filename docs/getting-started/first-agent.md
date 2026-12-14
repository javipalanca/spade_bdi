# Your first BDI agent

A BDI agent is a SPADE agent that runs an AgentSpeak program. Its **beliefs** are what it knows, its **goals** what
it wants to achieve and its **plans** how to achieve them. This page creates an agent and works with its beliefs from
Python.

## The program

Write the program of the agent in a `.asl` file. This one has an initial goal (`!start`) and a plan to achieve it,
which adds a belief:

```text title="basic.asl"
!start.

+!start <-
    +car(red);
    .print("I have a car").

+car(Color) <-
    .print("My car is ", Color).
```

The second plan runs every time the agent gets a new `car` belief. [The AgentSpeak language](../guides/agentspeak.md)
explains the syntax.

## The agent

Create a `BDIAgent` with its JID, its password and the path of its program, and start it:

```python title="basic.py"
import asyncio

import spade
from spade_bdi.bdi import BDIAgent


async def main():
    agent = BDIAgent("basic@localhost", "secret", "basic.asl")
    await agent.start()
    await asyncio.sleep(1)
    print(agent.bdi.get_beliefs())
    await agent.stop()


if __name__ == "__main__":
    spade.run(main(), embedded_xmpp_server=True)
```

`embedded_xmpp_server=True` runs the XMPP server of SPADE in the same process, and the agent registers itself in it.
To use another XMPP server, remove it and use a JID and a password of that server.

## Beliefs from Python

`agent.bdi` is the behaviour that runs the program (a [`BDIBehaviour`](../reference/bdi_behaviour.md)). Use it to work with
the beliefs of the agent from Python, for example from another behaviour that reads a sensor.

Set a belief. It replaces the beliefs with the same name and number of arguments, and triggers the plans for its
addition (`+car(Color)`):

```python
agent.bdi.set_belief("car", "blue")
```

Read the first belief with a name, or the first belief of each name:

```python
agent.bdi.get_belief("car")        # 'car(blue)'
agent.bdi.get_belief_value("car")  # ('blue',)
agent.bdi.get_beliefs()            # ['car(blue)']
```

`get_belief_value()` returns the arguments of the belief as a tuple of strings, keeping the commas and nested terms
of each argument. It returns an empty tuple for a belief without arguments and `None` if there is no belief with that
name. If the beliefs with that name were all removed, `get_belief()` and `get_belief_value()` raise
`BeliefNotInitiated`.

The arguments can be strings (which become atoms), numbers, and lists or tuples (which become AgentSpeak lists):

```python
agent.bdi.set_belief("route", "valencia", ["madrid", "zaragoza"], 350)
```

Remove a belief:

```python
agent.bdi.remove_belief("car", "blue")
```

For a belief with several values at once (for example, one per visible object), set them all with `set_beliefs()`.
It leaves exactly those beliefs: the values that don't change generate no event, those no longer present are removed
(with no values, all of them), and only the new ones trigger the `+name(...)` plans:

```python
agent.bdi.set_beliefs("enemy", [(1, 10.5), (2, 7.0)])  # enemy(1, 10.5) and enemy(2, 7.0)
agent.bdi.set_beliefs("enemy", [])                     # no enemy beliefs
```

`set_belief()` adds a belief and keeps the others with the same name, as `+name(...)` does in AgentSpeak:
`set_belief("enemy", 1)` and then `set_belief("enemy", 2)` leave `enemy(1)` and `enemy(2)`. A belief the agent
already has generates no event.

For a value that changes (the health, a position...), replace it with `replace=True`, as `-+name(...)` does: it
replaces the beliefs with the same name and number of arguments, even those set earlier in the same reasoning cycle.
`set_belief("health", 90, replace=True)` and then `set_belief("health", 80, replace=True)` leave only `health(80)`,
and both trigger the `+health(H)` plans.

The beliefs set from Python have the source `percept`: for the agent, they come from its environment.

## The reasoning cycle

The `BDIBehaviour` runs one reasoning cycle after another while there is work to do: new beliefs, messages, or
intentions that can go on. When there is none, it sleeps until a belief changes (`set_belief()`, `set_beliefs()`,
`remove_belief()`), a message arrives or a `.wait(ms)` ends, so idle agents don't use the CPU. It checks again at
least every `BDIBehaviour.IDLE_MAX_SLEEP` seconds (0.1 by default). If you change the state of the agent by other
means (for example, appending to `agent.bdi_intention_buffer`), call `agent.bdi.wake()`.

When a plan fails (a subgoal without an applicable plan, a test goal without a matching belief, or an action that
fails), the agent drops that intention, logs a warning and goes on with the others (see
[failures](../guides/plans.md#failures)).

## Pause and resume

`agent.pause_bdi()` stops the reasoning of the agent (its intentions don't run) and `agent.resume_bdi()` resumes it.
`agent.set_asl("other.asl")` loads another program, and `agent.reload_asl()` loads the same file again after you edit
it, keeping the beliefs of the agent. While the reasoning is paused, `await agent.step_bdi()` runs one reasoning cycle.
A program with errors raises `AslProgramError`, whose `problems` say where they are; when reloading, the agent then
goes on with the program it had.

## Next steps

- [The AgentSpeak language](../guides/agentspeak.md), [plans](../guides/plans.md) and [lists](../guides/lists.md).
- [Communication](../guides/communication.md) between BDI agents.
- [Custom actions and functions](../guides/custom-actions.md) written in Python.
- The [BDI inspector](../guides/inspector.md) of the web interface.
