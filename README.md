<p align="center">
  <img src="https://raw.githubusercontent.com/javipalanca/spade/master/docs/assets/images/spade_logo.png" alt="SPADE" width="360">
</p>

<h1 align="center">SPADE-BDI</h1>

<p align="center">
  <b>Hybrid agents with a BDI (Belief-Desire-Intention) layer for <a href="https://spadeagents.eu">SPADE</a></b>,
  programmed in AgentSpeak.
</p>

<p align="center">
  <a href="https://pypi.org/project/spade_bdi/"><img src="https://img.shields.io/pypi/v/spade_bdi.svg" alt="PyPI"></a>
  <a href="https://pypi.org/project/spade_bdi/"><img src="https://img.shields.io/pypi/pyversions/spade_bdi.svg" alt="Python versions"></a>
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/pypi/l/spade_bdi" alt="MIT License"></a>
  <a href="https://pepy.tech/project/spade_bdi"><img src="https://pepy.tech/badge/spade_bdi" alt="Downloads"></a>
  <a href="https://github.com/javipalanca/spade_bdi/actions/workflows/python-package.yml"><img src="https://github.com/javipalanca/spade_bdi/actions/workflows/python-package.yml/badge.svg" alt="Continuous Integration"></a>
  <a href="https://coveralls.io/github/javipalanca/spade_bdi?branch=master"><img src="https://coveralls.io/repos/github/javipalanca/spade_bdi/badge.svg?branch=master" alt="Coverage"></a>
  <a href="https://spadeagents.eu/docs/spade_bdi/"><img src="https://img.shields.io/badge/docs-spadeagents.eu-2f6bff" alt="Documentation"></a>
</p>

---

SPADE-BDI agents run an **AgentSpeak** program: their **beliefs** describe the world, their **goals** say what they
want to achieve, and their **plans** say how. They are also SPADE agents, so they mix Python behaviours with their
BDI reasoning and talk to other agents through XMPP.

📖 **Documentation:** [stable](https://spadeagents.eu/docs/spade_bdi/) ·
[develop](https://spadeagents.eu/docs/spade_bdi/develop/)

## Features

- Create agents that parse and execute AgentSpeak (`.asl`) programs.
- Manage beliefs and goals from Python or AgentSpeak.
- Add custom actions and functions written in Python.
- Exchange beliefs, goals and plans using `tell`, `untell`, `achieve`, `unachieve`, `tellHow`, `untellHow` and
  `askHow`.
- Handle structured message arguments and share matching plans between agents.
- Inspect the reasoning of the agent in its web interface: beliefs, intentions, plans, the program and a live trace.

Only exchange plans with trusted agents: receiving a plan can change an agent's behaviour.

## Installation

SPADE-BDI supports Python 3.11 through 3.14:

```bash
pip install spade_bdi
```

## Example

Create a `basic.asl` file:

```
!start.
+!start <- +car(red).
```

Then run the agent with the XMPP server built into SPADE:

```python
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

See the [examples](https://github.com/javipalanca/spade_bdi/tree/master/examples) and the
[documentation](https://spadeagents.eu/docs/spade_bdi/) for messaging, custom actions and the BDI inspector.

## License

SPADE-BDI is free software under the [MIT License](LICENSE).
