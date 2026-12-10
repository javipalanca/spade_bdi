from collections import defaultdict, deque
from typing import Any

import agentspeak as asp
from agentspeak import runtime as asp_runtime, stdlib as asp_stdlib
from loguru import logger
from spade.agent import Agent
from spade.template import Template

from spade_bdi.bdi_behaviour import BDIBehaviour
from spade_bdi.tracing import TracedActions, TracedAgent, locate_instructions

PERCEPT_TAG = frozenset([asp.Literal("source", (asp.Literal("percept"),))])


def _record_plan_sources(bdi_agent, ast_agent, source=None):
    lines = source.splitlines() if source else []
    starts = sorted(
        location.lineno
        for location in (getattr(p, "loc", None) for p in ast_agent.plans)
        if location is not None
    )
    indices = defaultdict(int)
    for ast_plan in ast_agent.plans:
        event = ast_plan.event
        key = (event.trigger, event.goal_type, event.head.functor, len(event.head.terms))
        plan = bdi_agent.plans[key][indices[key]]
        plan._spade_bdi_source = f"{ast_plan}."
        location = getattr(ast_plan, "loc", None)
        plan._spade_bdi_line = getattr(location, "lineno", None)
        plan._spade_bdi_event = str(event)
        plan._spade_bdi_context = (
            str(ast_plan.context) if ast_plan.context is not None else "true"
        )
        if lines and plan._spade_bdi_line:
            start = plan._spade_bdi_line
            end = next((n - 1 for n in starts if n > start), len(lines))
            locate_instructions(plan, lines, start, end)
        indices[key] += 1


class BDIAgent(Agent):
    """A SPADE agent whose behaviour is an AgentSpeak program.

    The agent runs its program in a `BDIBehaviour`, available as `agent.bdi`, and
    exchanges beliefs, goals and plans with other BDI agents through `.send`.

    With `trace=True` (the default) the agent publishes its reasoning (beliefs,
    goals, plans, intentions and actions) in its events (`agent.events`, with
    SPADE 4.3 or later), and its web interface has a BDI inspector.

    Args:
        jid: The JID of the agent.
        password: The password of the agent.
        asl: The path of its AgentSpeak (`.asl`) program.
        actions: The `agentspeak.Actions` of the agent; by default, those of the
            AgentSpeak standard library.
        *args: Other arguments of `spade.agent.Agent`.
        trace: Whether to publish the reasoning and add the BDI inspector.
        **kwargs: Other keyword arguments of `spade.agent.Agent`.
    """

    def __init__(
        self,
        jid: str,
        password: str,
        asl: str,
        actions: asp.Actions | None = None,
        *args: Any,
        trace: bool = True,
        **kwargs: Any,
    ):
        self.asl_file = asl
        self.asl_source = None
        self.bdi_trace = trace
        self.bdi_enabled = False
        self.bdi_intention_buffer = deque()
        self.bdi: BDIBehaviour = None
        self.bdi_agent = None

        super().__init__(jid, password, *args, **kwargs)

        template = Template(metadata={"performative": "BDI"})
        self.add_behaviour(BDIBehaviour(), template)

        self.bdi_env = asp_runtime.Environment()
        self.bdi_actions = asp.Actions(asp_stdlib.actions) if not actions else actions
        self.bdi.add_actions()
        self.add_custom_actions(self.bdi_actions)
        self._load_asl()
        if trace and hasattr(self, "web") and hasattr(self.web, "add_extension"):
            from spade_bdi.web import BDIWebExtension

            self.web.add_extension(BDIWebExtension())

    def add_custom_actions(self, actions: asp.Actions) -> None:  # pragma: no cover
        """Override it to add your own actions and functions to the program.

        Args:
            actions: The `agentspeak.Actions` of the agent: decorate your
                functions with `actions.add_function` or `actions.add`.
        """

    def pause_bdi(self) -> None:
        """Pause the reasoning of the agent: its intentions stop running."""
        changed = self.bdi_enabled
        self.bdi_enabled = False
        if changed:
            self._publish_bdi("bdi.state", enabled=False)

    def resume_bdi(self) -> None:
        """Resume the reasoning of the agent."""
        changed = not self.bdi_enabled
        self.bdi_enabled = True
        if changed:
            self._publish_bdi("bdi.state", enabled=True)
        if self.bdi is not None and hasattr(self.bdi, "wake"):
            self.bdi.wake()

    def _publish_bdi(self, kind, **data):
        events = getattr(self, "events", None)
        if self.bdi_trace and events is not None and hasattr(events, "publish"):
            events.publish(kind, **data)

    def add_behaviour(self, behaviour, template=None):
        if isinstance(behaviour, BDIBehaviour):
            self.bdi = behaviour
        super().add_behaviour(behaviour, template)

    def set_asl(self, asl_file: str) -> None:
        """Load another AgentSpeak program, replacing the current one.

        Args:
            asl_file: The path of the new program.
        """
        self.asl_file = asl_file
        self._load_asl()

    def _load_asl(self):
        self.pause_bdi()
        try:
            with open(self.asl_file) as source:
                self.asl_source = source.read()
                source.seek(0)
                # The runtime's compiled plans do not retain their original AST.
                ast_agent, self.bdi_agent = self.bdi_env._build_agent(
                    source,
                    TracedActions(self.bdi_actions),
                    agent_cls=TracedAgent,
                    name=str(self.jid).split("@")[0],
                )
            _record_plan_sources(self.bdi_agent, ast_agent, self.asl_source)
            self.bdi_agent.name = self.jid
            self.bdi_agent.number_plans()
            self.bdi_agent.adopt_intentions()
            events = getattr(self, "events", None)
            if self.bdi_trace and events is not None and hasattr(events, "publish"):
                self.bdi_agent.publish = events.publish
            self._publish_bdi("bdi.asl.loaded", file=str(self.asl_file))
            self.resume_bdi()
        except FileNotFoundError:
            logger.info(
                "Warning: ASL specified for {} does not exist. Disabling BDI.".format(
                    self.jid
                )
            )
            self.asl_file = None
            self.asl_source = None
            self.pause_bdi()
