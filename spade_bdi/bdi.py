import logging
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


class AslProgramError(asp.AggregatedError):
    """An AgentSpeak program that cannot be loaded because it has errors.

    Attributes:
        problems: The errors and warnings, as dicts with ``line``, ``column``,
            ``level`` and ``message`` (``line`` and ``column`` may be None).
        source: The program with the errors.
    """

    def __init__(
        self,
        num_errors: int,
        num_warnings: int,
        problems: list[dict[str, Any]],
        source: str | None = None,
    ):
        super().__init__(num_errors, num_warnings)
        self.problems = problems
        self.source = source

    def __str__(self) -> str:
        details = "; ".join(
            f"line {p['line']}: {p['message']}" if p["line"] else p["message"]
            for p in self.problems
            if p["level"] == "error"
        )
        return f"{super().__str__()}: {details}" if details else super().__str__()


class _Problems(logging.Handler):
    """Collects the errors that the AgentSpeak parser and compiler log."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.problems: list[dict[str, Any]] = []

    def emit(self, record: logging.LogRecord) -> None:
        location = record.__dict__.get("loc")
        self.problems.append(
            {
                "line": getattr(location, "lineno", None),
                "column": getattr(location, "startcol", -1) + 1 if location else None,
                "level": record.levelname.lower(),
                "message": record.getMessage(),
            }
        )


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
        key = (
            event.trigger,
            event.goal_type,
            event.head.functor,
            len(event.head.terms),
        )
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

    def _build_program(self) -> tuple[Any, Any, str]:
        """Parse and compile the program in ``asl_file``.

        Returns:
            The AST, the new AgentSpeak agent and the source of the program.

        Raises:
            FileNotFoundError: If the file does not exist.
            AslProgramError: If the program has errors.
        """
        with open(self.asl_file) as file:
            source = file.read()
            file.seek(0)
            problems = _Problems()
            agentspeak_logger = asp_runtime.LOGGER
            agentspeak_logger.addHandler(problems)
            try:
                # The runtime's compiled plans do not retain their original AST.
                ast_agent, bdi_agent = self.bdi_env._build_agent(
                    file,
                    TracedActions(self.bdi_actions),
                    agent_cls=TracedAgent,
                    name=str(self.jid).split("@")[0],
                )
            except asp.AggregatedError as error:
                raise AslProgramError(
                    error.num_errors, error.num_warnings, problems.problems, source
                ) from None
            finally:
                agentspeak_logger.removeHandler(problems)
        _record_plan_sources(bdi_agent, ast_agent, source)
        bdi_agent.name = self.jid
        bdi_agent.number_plans()
        bdi_agent.adopt_intentions()
        return ast_agent, bdi_agent, source

    def _install_program(self, bdi_agent: Any, source: str) -> None:
        self.bdi_agent = bdi_agent
        self.asl_source = source
        events = getattr(self, "events", None)
        if self.bdi_trace and events is not None and hasattr(events, "publish"):
            self.bdi_agent.publish = events.publish

    def _load_asl(self):
        self.pause_bdi()
        try:
            _, bdi_agent, source = self._build_program()
        except FileNotFoundError:
            logger.info(
                "Warning: ASL specified for {} does not exist. Disabling BDI.".format(
                    self.jid
                )
            )
            self.asl_file = None
            self.asl_source = None
            self.pause_bdi()
            return
        self._install_program(bdi_agent, source)
        self._publish_bdi("bdi.asl.loaded", file=str(self.asl_file))
        self.resume_bdi()

    def reload_asl(self, keep_beliefs: bool = True) -> None:
        """Load again the program of the agent, e.g. after editing its file.

        The plans and rules are the ones of the file now, and the initial goals of
        the program are adopted again; the intentions that were running are
        dropped. If the reasoning was paused, it stays paused.

        If the program has errors, nothing changes and the agent goes on with the
        program it had.

        Args:
            keep_beliefs: Whether the agent keeps what it believes now. Then the
                initial beliefs of the program are only added for the beliefs
                (name and arity) that the agent has none of. With False, the
                agent starts again from the beliefs of the program.

        Raises:
            FileNotFoundError: If the file of the program does not exist.
            AslProgramError: If the program has errors.
            RuntimeError: If the agent has no program file.
        """
        if not self.asl_file:
            raise RuntimeError("The agent has no AgentSpeak program file")
        _, bdi_agent, source = self._build_program()
        old = self.bdi_agent
        if old is not None:
            bdi_agent.cycles = getattr(old, "cycles", 0)
            if keep_beliefs:
                beliefs = {
                    group: set(items) for group, items in old.beliefs.items() if items
                }
                for group, items in bdi_agent.beliefs.items():
                    if items and group not in beliefs:
                        beliefs[group] = set(items)
                bdi_agent.beliefs.clear()
                bdi_agent.beliefs.update(beliefs)
        self._install_program(bdi_agent, source)
        self._publish_bdi(
            "bdi.asl.loaded",
            file=str(self.asl_file),
            reloaded=True,
            kept_beliefs=keep_beliefs,
        )
        if self.bdi is not None and hasattr(self.bdi, "wake"):
            self.bdi.wake()

    async def step_bdi(self) -> bool:
        """Run one reasoning cycle while the reasoning is paused.

        A cycle reads a message, handles the pending events (new beliefs and
        goals) and runs one step of an intention.

        Returns:
            Whether an intention ran a step.

        Raises:
            RuntimeError: If the reasoning is not paused or there is no program.
        """
        if self.bdi_enabled:
            raise RuntimeError("Pause the reasoning before running it step by step")
        if self.bdi_agent is None or self.bdi is None:
            raise RuntimeError("The agent has no AgentSpeak program")
        before = getattr(self.bdi_agent, "cycles", 0)
        await self.bdi._reason()
        cycles = getattr(self.bdi_agent, "cycles", 0)
        self._publish_bdi("bdi.step", cycle=cycles, ran=cycles > before)
        return cycles > before
