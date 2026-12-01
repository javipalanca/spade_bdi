=============================
Creating a BDI Agent in SPADE
=============================

Belief-Desire-Intention (BDI) agents are a cornerstone of modern agent-based systems.
In SPADE (Smart Python multi-Agent Development Environment), creating a BDI agent involves managing the agent's beliefs, desires, and intentions in a dynamic environment.
This section provides a guide on setting up and managing a BDI agent in SPADE.

Initial Setup of a BDI Agent
============================

1. **Agent Creation**:

   - To create a BDI agent, you need to define its Jabber Identifier (JID) and password. The agent is also associated with an AgentSpeak file that defines its initial behaviors.

   - **Initialization Code**::

       from spade import BDIAgent
       agent = BDIAgent("youragent@yourserver.com", "password", "initial_plan.asl")
       await agent.start()

2. **Defining Initial Beliefs**:

   - The initial beliefs of the agent can be defined in the AgentSpeak file or programmatically set after the agent starts.

Managing Beliefs
================

1. **Setting Beliefs**:

   - Beliefs represent the agent's knowledge about the world and can be added or updated using the `set_belief` method.

   - **Example Code**::

       agent.bdi.set_belief("key", "value")

   ``set_belief`` treats the belief as single-valued: any other belief with the same
   functor and arity is removed, even one set earlier in the same reasoning cycle, so
   ``set_belief("health", 90)`` followed by ``set_belief("health", 80)`` leaves only
   ``health(80)`` (both updates still fire the ``+health(H)`` plans). Setting the current
   value again generates no event.

   For percepts with several simultaneous values (one per visible object, per neighbour,
   ...) use ``set_beliefs``, which replaces the whole set at once::

       agent.bdi.set_beliefs("enemy", [(1, 10.5), (2, 7.0)])  # enemy(1,10.5), enemy(2,7.0)
       agent.bdi.set_beliefs("enemy", [(2, 6.5)])             # enemy(2,6.5) only
       agent.bdi.set_beliefs("enemy", [])                     # no enemy beliefs left

   Unchanged values generate no event, values no longer present are removed and only new
   values are added (firing the ``+enemy(...)`` plans).

2. **Retrieving Beliefs**:

   - To access the current beliefs of the agent, use methods like `get_belief` or `get_beliefs`.

   - **Example Code**::

       current_belief = agent.bdi.get_belief("key")
       all_beliefs = agent.bdi.get_beliefs()

   ``get_belief_value("key")`` returns the first matching belief's arguments as
   a tuple of strings, preserving commas and nested terms within each argument.
   It returns an empty tuple for a belief without arguments and ``None`` if no
   matching belief group exists. An empty matching group raises
   ``BeliefNotInitiated``, as with ``get_belief``.

3. **Removing Beliefs**:

   - Beliefs can be dynamically removed using the `remove_belief` method.

   - **Example Code**::

       agent.bdi.remove_belief("key")

The Reasoning Cycle
===================

- The BDI behaviour runs one reasoning cycle after another while there is work to do
  (queued events, messages or intentions that can progress). When there is none, it sleeps
  until a belief changes (``set_belief``, ``set_beliefs``, ``remove_belief``), a message
  arrives, a ``.wait(ms)`` deadline is due, or at most ``BDIBehaviour.IDLE_MAX_SLEEP``
  seconds (0.1 by default). If you change the agent's state by other means (for example
  appending to ``bdi_intention_buffer``), call ``agent.bdi.wake()``.

- A plan failure (a test goal with no matching belief, an internal action that fails or
  raises an exception, an achievement goal with no applicable plan) drops the failing
  intention or event and logs a warning; the agent keeps reasoning.

Creating a BDI agent in SPADE involves initializing the agent with its credentials and defining its initial set of beliefs and plans.
The agent's beliefs are dynamically managed, allowing it to adapt to changes in the environment.
SPADE's framework offers a flexible and powerful platform for developing sophisticated BDI agents in multi-agent systems.
