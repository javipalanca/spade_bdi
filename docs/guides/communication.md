# Communication

BDI agents talk to each other with the `.send` action. A message carries a belief, a goal or a plan, and its
**illocution** (the kind of communicative act) says what the receiver does with it.

## Sending messages

```text
.send(Receiver, Illocution, Content)
```

- `Receiver`: the JID of the receiver, such as `"bob@localhost"`, or a list of JIDs to send the message to several
  agents.
- `Illocution`: one of the illocutions below.
- `Content`: the belief, goal or plan. Its arguments can be numbers, strings, lists and nested terms.

The messages of SPADE-BDI are SPADE messages with the metadata `performative: BDI`. The `BDIBehaviour` of the receiver
handles them.

## Illocutions

`tell`
:   Informs the receiver of a belief, which it adds with the sender as its source:

    ```text
    .send("bob@localhost", tell, weather(raining));
    ```

`untell`
:   Informs the receiver that a belief it was told is no longer true. The receiver removes it:

    ```text
    .send("bob@localhost", untell, weather(raining));
    ```

`achieve`
:   Asks the receiver to achieve a goal, like a request or a command:

    ```text
    .send("bob@localhost", achieve, fix_the_leak);
    ```

`unachieve`
:   Asks the receiver to drop a goal that it was asked to achieve:

    ```text
    .send("bob@localhost", unachieve, fix_the_leak);
    ```

`tellHow`
:   Sends plans to the receiver, which adds them to its plan library:

    ```text
    .send("bob@localhost", tellHow, "+!solve_problem <- !gather_data; !analyze_data.");
    ```

`untellHow`
:   Asks the receiver to remove a plan, by its name:

    ```text
    .send("bob@localhost", untellHow, "@plan_name");
    ```

`askHow`
:   Asks the receiver for its plans to achieve a goal:

    ```text
    .send("bob@localhost", askHow, learn_chess);
    ```

    A bare functor (`learn_chess`) asks for the plans with that name, of any arity and event type. A literal such as
    `learn_chess(X)` also restricts the arity, and an event such as `"+!learn_chess(X)"` also restricts the trigger and
    the goal type. The receiver sends each matching plan back in its own `tellHow` message. Plans received through
    `tellHow` can be shared again; plans added directly to the AgentSpeak runtime, without their source, can't.

## An example

A sender tells a belief to a receiver, which reacts to it:

```text title="sender.asl"
!start.

+!start <-
    .send("receiver@localhost", tell, hello(42)).
```

```text title="receiver.asl"
+hello(X)[source(Sender)] <-
    .print("Got hello", X, "from", Sender).
```

## Starting the agents together

If the sender starts first, its `!start` may send the message before the receiver exists, and the message is lost.
Start them together, at a barrier (SPADE 4.3 or later): each agent waits, without reasoning, until all of them have
started, and then they all begin at once.

```python
import spade
from spade_bdi.bdi import BDIAgent


async def main():
    receiver = BDIAgent("receiver@localhost", "secret", "receiver.asl")
    sender = BDIAgent("sender@localhost", "secret", "sender.asl")
    await spade.start_agents([receiver, sender], barrier=True)
```

The agents of several programs or machines meet with `agent.start(barrier=spade.Barrier(name, jids))`, with the same
name and JIDs in every program: see
[Starting agents together](https://spadeagents.eu/docs/spade/develop/guides/barrier/) in the SPADE documentation.

The `examples/` folder of the repository has an example of each illocution (see [Examples](../examples.md)); they
all start their agents together.

## Security

Malformed messages and unknown illocutions are logged and rejected without stopping the BDI behaviour. But SPADE-BDI
doesn't authorize the senders: any agent can tell beliefs, ask for goals or send plans.

!!! warning
    Receiving a plan (`tellHow`) changes what an agent does. Only exchange plans with trusted agents, and restrict
    which agents may send messages to your BDI agents and change their beliefs or plans.
