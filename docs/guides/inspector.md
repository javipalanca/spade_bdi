# BDI inspector

With SPADE 4.3 or later, a BDI agent publishes its reasoning in its events (`agent.events`), and its web interface has
a **BDI inspector**. Start the web server of the agent and open the **BDI** entry of its menu (`/spade/ext/bdi/`):

```python
agent = BDIAgent("trader@localhost", "secret", "trader.asl")
await agent.start()
agent.web.start(hostname="localhost", port=10000)
# open http://localhost:10000/spade/ext/bdi/
```

The example `examples/web_inspector` runs a trader and a bank to try it:

```bash
python examples/web_inspector/run_example.py
```

The inspector also adds a card to the dashboard of the agent and a panel to the page of its `BDIBehaviour`.

## Mental state

The beliefs of the agent, with their source (`self`, `percept` or the agent that told them). Its active intentions:
each stack of goals, with the plan it runs, the line of the program where it is and what it waits for. And the live
reasoning: goals, chosen plans, actions, belief changes and the output of `.print`.

From this page you can add and remove beliefs, ask the agent to achieve a goal, and pause or resume its reasoning.

![The mental state of a BDI agent](../assets/images/inspector_mind.png)

## Trace

Each intention, newest first, with the plan that the agent chose for it (and its context) and everything it did: its
subgoals, actions and belief changes. A goal that pursues itself again (a loop such as `+!trade <- ...; !trade.`) is
shown as a sequence. The trace can be exported as JSON lines.

![The trace of the reasoning](../assets/images/inspector_trace.png)

## Plans and program

The plan library, with how many times each plan was chosen, and the AgentSpeak program, with the lines that the
intentions run now and the lines with recent activity.

![The program of the agent](../assets/images/inspector_program.png)

## Step by step and reloading the program

Pause the reasoning and press **Step** to run one reasoning cycle at a time: the agent reads a message, handles the new
beliefs and goals, and runs one step of an intention. The mental state, the trace and the lines of the program follow
each step, which is handy to understand a program or to show how an agent reasons.

Edit the `.asl` file and press **Reload** to load it again without stopping the agent. The agent keeps what it
believes (in the *Program* tab you can untick *keep beliefs* to start again from the beliefs of the program), drops
the intentions it had and adopts the initial goals of the program again. If it was paused, it stays paused. If the
file has errors, the agent goes on with the program it had, and the *Program* tab marks the lines with errors.

From code, the same is `await agent.step_bdi()` and `agent.reload_asl(keep_beliefs=True)`.

## Events

The reasoning is published as events of the agent, which other code can read (`agent.events.list(kinds=["bdi"])`)
or follow (`agent.events.subscribe(["bdi"])`):

| Kind | When |
| --- | --- |
| `bdi.belief.added` | A belief is added (`belief`, `source`). |
| `bdi.belief.removed` | A belief is removed. |
| `bdi.goal` | An achievement goal is posted (`event`). |
| `bdi.goal.failed` | No plan is applicable to a goal (`error`). |
| `bdi.plan.selected` | A plan is chosen: a new intention (`intention`, `parent`, `plan`, `context`). |
| `bdi.action` | An internal action runs (`action`, `args`, `line`; `text` for `.print`). |
| `bdi.intention.finished` | An intention ends. |
| `bdi.intention.failed` | An intention fails (`error`, `line`). |
| `bdi.plans` | Plans are told or untold (`tellHow`). |
| `bdi.state` | The reasoning is paused or resumed. |
| `bdi.asl.loaded` | The program is loaded (`reloaded` and `kept_beliefs` when it is reloaded). |
| `bdi.step` | A cycle runs step by step (`cycle`, `ran`: whether an intention ran a step). |

## JSON API

The inspector uses a JSON API under `/spade/api/bdi`, which you can use from other tools too:

| Method and path | What it does |
| --- | --- |
| `GET /spade/api/bdi` | The mental state: beliefs, plans, intentions and counters. |
| `GET /spade/api/bdi/source` | The AgentSpeak program. |
| `POST /spade/api/bdi/beliefs` | Add a belief (`{"belief": "price(10)"}`). |
| `POST /spade/api/bdi/beliefs/remove` | Remove a belief. |
| `POST /spade/api/bdi/goals` | Achieve a goal (`{"goal": "buy"}`). |
| `POST /spade/api/bdi/pause`, `/resume` | Pause or resume the reasoning. |
| `POST /spade/api/bdi/step` | Run one reasoning cycle while paused (`409` if it is not paused). |
| `POST /spade/api/bdi/reload` | Load the program again (`{"keep_beliefs": false}` to start from its beliefs). If the program has errors, `422` with the `problems` (`line`, `column`, `level`, `message`). |

The `POST` requests need a JSON body and come from the pages of the agent (see the
[web interface](https://spadeagents.eu/docs/spade/guides/web/) of SPADE).

## Without the inspector

To run an agent without tracing its reasoning (and without the inspector), create it with `trace=False`:

```python
agent = BDIAgent("quiet@localhost", "secret", "agent.asl", trace=False)
```
