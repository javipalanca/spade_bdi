---
title: Home
hide:
  - navigation
description: SPADE-BDI, a SPADE plugin to create hybrid agents with a BDI (Belief-Desire-Intention) layer programmed in AgentSpeak.
---

# SPADE-BDI { .hero-title }

<div class="hero-section" markdown>
<img src="assets/images/spade_logo.png" alt="SPADE" class="hero-logo">
<p class="hero-subtitle">
<strong>BDI</strong>: hybrid agents for SPADE with a Belief-Desire-Intention layer programmed in AgentSpeak. Their
beliefs describe the world, their goals say what they want to achieve, and their plans say how.
</p>
<div class="hero-buttons">
<a href="getting-started/first-agent/" class="hero-button">🚀 Your first BDI agent</a>
<a href="getting-started/installation/" class="hero-button">📦 Installation</a>
<a href="https://github.com/javipalanca/spade_bdi" class="hero-button" target="_blank">📂 GitHub</a>
</div>
</div>

## Key features

<div class="grid cards" markdown>

-   :material-script-text:{ .lg .middle } **AgentSpeak programs**

    ---

    Write the reasoning of your agents in AgentSpeak, the language of Jason: beliefs, goals and plans in a `.asl`
    file.

-   :material-language-python:{ .lg .middle } **Python and BDI together**

    ---

    A BDI agent is a SPADE agent: add Python behaviours, and read and change its beliefs from Python with
    `agent.bdi`.

-   :material-message-text:{ .lg .middle } **Communication**

    ---

    Share beliefs, goals and plans with other agents with `tell`, `untell`, `achieve`, `unachieve`, `tellHow`,
    `untellHow` and `askHow`.

-   :material-function-variant:{ .lg .middle } **Custom actions**

    ---

    Extend the language with your own actions and functions written in Python.

-   :material-brain:{ .lg .middle } **BDI inspector**

    ---

    Follow the reasoning of your agents in their web interface: beliefs, intentions, plans, the program and a live
    trace.

-   :material-puzzle:{ .lg .middle } **A SPADE plugin**

    ---

    Based on [SPADE](https://spadeagents.eu/docs/spade/) and its XMPP communication: BDI agents talk to any other
    SPADE agent.

</div>

## In a nutshell

```text title="basic.asl"
!start.

+!start <-
    +car(red);
    .print("I have a car").
```

```python title="basic.py"
import asyncio

import spade
from spade_bdi.bdi import BDIAgent


async def main():
    agent = BDIAgent("basic@localhost", "secret", "basic.asl")
    await agent.start()
    await asyncio.sleep(1)
    print(agent.bdi.get_beliefs())  # ['car(red)']
    await agent.stop()


if __name__ == "__main__":
    spade.run(main(), embedded_xmpp_server=True)
```

[Your first BDI agent](getting-started/first-agent.md) explains it step by step.

!!! warning "Only exchange plans with trusted agents"
    Receiving a plan (`tellHow`) changes what an agent does. Restrict which agents may send messages to your BDI
    agents and change their beliefs or plans.
