=============
BDI inspector
=============

With SPADE 4.3 or later, a BDI agent publishes its reasoning in its events
(``agent.events``) and its web interface has a **BDI inspector**: start the web
server of the agent and open the **BDI** entry of its menu
(``/spade/ext/bdi/``)::

    agent = BDIAgent("trader@localhost", "secret", "trader.asl")
    await agent.start()
    agent.web.start(hostname="localhost", port=10000)
    # open http://localhost:10000/spade/ext/bdi/

The example ``examples/web_inspector`` runs a trader and a bank to try it::

    python examples/web_inspector/run_example.py

Mental state
------------

The beliefs of the agent (with their source: ``self``, ``percept`` or the agent
that told them), its active intentions (each stack of goals, with the plan it
runs, the line of the program where it is and what it waits for) and the live
reasoning: goals, chosen plans, actions, belief changes and the output of
``.print``. You can add and remove beliefs, ask the agent to achieve a goal, and
pause or resume its reasoning.

.. image:: images/inspector_mind.png
   :alt: The mental state of a BDI agent

Trace
-----

Each intention, newest first, with the plan the agent chose for it (and its
context) and everything it did: its subgoals, actions and belief changes. A goal
that pursues itself again (a loop such as ``+!trade <- ...; !trade.``) is shown
as a sequence. The trace can be exported as JSON lines.

.. image:: images/inspector_trace.png
   :alt: The trace of the reasoning

Plans and program
-----------------

The plan library, with how many times each plan was chosen, and the AgentSpeak
program with the lines that the intentions run now and the lines with recent
activity.

.. image:: images/inspector_program.png
   :alt: The program of the agent

Events
------

The reasoning is published as events of the agent, which other code can read
(``agent.events.list(kinds=["bdi"])``) or follow
(``agent.events.subscribe(["bdi"])``):

=========================== ==================================================
Kind                        When
=========================== ==================================================
``bdi.belief.added``        A belief is added (``belief``, ``source``).
``bdi.belief.removed``      A belief is removed.
``bdi.goal``                An achievement goal is posted (``event``).
``bdi.goal.failed``         No plan is applicable to a goal (``error``).
``bdi.plan.selected``       A plan is chosen: a new intention (``intention``,
                            ``parent``, ``plan``, ``context``).
``bdi.action``              An internal action runs (``action``, ``args``,
                            ``line``; ``text`` for ``.print``).
``bdi.intention.finished``  An intention ends.
``bdi.intention.failed``    An intention fails (``error``, ``line``).
``bdi.plans``               Plans are told or untold (``tellHow``).
``bdi.state``               The reasoning is paused or resumed.
``bdi.asl.loaded``          The program is loaded.
=========================== ==================================================

To run an agent without tracing its reasoning (and without the inspector), create
it with ``trace=False``::

    agent = BDIAgent("quiet@localhost", "secret", "agent.asl", trace=False)
