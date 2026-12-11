"""
The BDI inspector of the web interface of a BDI agent: its page (``/spade/ext/bdi/``)
and its JSON API (``/spade/api/bdi``). It needs SPADE 4.3 or later.
"""

import json
from pathlib import Path
from typing import Any

import agentspeak as asp
from agentspeak import runtime as asp_runtime
from aiohttp import web as aioweb
from spade.web.api import action, json_body, json_error, json_response, require_alive
from spade.web.extensions import WebExtension

from spade_bdi.tracing import (
    PERCEPT,
    annotations_text,
    instruction_line,
    literal_source,
    literal_text,
    plan_context,
    plan_event,
    plan_label,
)
from spade_bdi.utils import as_agentspeak_term, parse_literal

STATIC_PATH = Path(__file__).resolve().parent / "static"


def _waiting(agent: Any, intention: Any) -> dict[str, Any] | None:
    waiter = intention.waiter
    if waiter is None:
        return None
    waiting: dict[str, Any] = {}
    if waiter.event is not None:
        waiting["event"] = str(waiter.event)
    if waiter.until is not None:
        waiting["seconds"] = max(0.0, waiter.until - agent.env.time())
    return waiting


def beliefs_info(bdi: Any) -> list[dict[str, Any]]:
    beliefs = []
    for group in bdi.beliefs.values():
        for belief in group:
            beliefs.append(
                {
                    "text": literal_text(belief),
                    "functor": belief.functor,
                    "arity": len(belief.args),
                    "source": literal_source(belief),
                    "annotations": annotations_text(belief),
                }
            )
    beliefs.sort(key=lambda b: (b["functor"], b["arity"], b["text"]))
    return beliefs


def plans_info(bdi: Any) -> list[dict[str, Any]]:
    plans = []
    for group in bdi.plans.values():
        for plan in group:
            number = bdi.plan_ids.get(plan) if hasattr(bdi, "plan_ids") else None
            plans.append(
                {
                    "id": number,
                    "event": plan_event(plan),
                    "label": plan_label(plan),
                    "trigger": plan.trigger.value,
                    "type": plan.goal_type.name,
                    "context": plan_context(plan),
                    "body": plan.str_body,
                    "source": getattr(plan, "_spade_bdi_source", None),
                    "line": getattr(plan, "_spade_bdi_line", None),
                    "uses": bdi.plan_uses.get(number, 0)
                    if hasattr(bdi, "plan_uses")
                    else 0,
                }
            )
    plans.sort(key=lambda p: (p["id"] is None, p["id"] or 0))
    return plans


def intentions_info(bdi: Any, source: str | None = None) -> list[dict[str, Any]]:
    traced = hasattr(bdi, "intention_id")
    lines = source.splitlines() if source else []
    stacks = []
    for stack in bdi.intentions:
        if not stack:
            continue
        frames = []
        for intention in stack:
            line = bdi.intention_line(intention) if traced else None
            if line is None:
                line = instruction_line(intention)
            code = lines[line - 1].strip() if line and line <= len(lines) else None
            frames.append(
                {
                    "id": bdi.intention_id(intention) if traced else None,
                    "event": bdi.intention_event(intention) if traced else None,
                    "goal": literal_text(intention.head_term)
                    if intention.head_term is not None
                    else None,
                    "plan": bdi.plan_ref(bdi.intention_plan(intention))
                    if traced
                    else None,
                    "line": line,
                    "code": code,
                    "waiting": _waiting(bdi, intention),
                }
            )
        stacks.append({"frames": frames})
    return stacks


def bdi_info(agent: Any) -> dict[str, Any]:
    """The mental state of a BDI agent."""
    bdi = agent.bdi_agent
    events = getattr(agent, "events", None)
    counts = getattr(events, "counts", {}) or {}
    info: dict[str, Any] = {
        "enabled": bool(agent.bdi_enabled),
        "asl": {"file": agent.asl_file},
        "traced": bool(getattr(bdi, "publish", None)),
        "counts": {k: v for k, v in counts.items() if k.startswith("bdi.")},
    }
    if bdi is None:
        info.update(beliefs=[], rules=[], plans=[], intentions=[], cycles=0)
        return info
    info.update(
        beliefs=beliefs_info(bdi),
        rules=[str(rule) for rules in bdi.rules.values() for rule in rules],
        plans=plans_info(bdi),
        intentions=intentions_info(bdi, agent.asl_source),
        cycles=getattr(bdi, "cycles", 0),
        actions=sorted(
            {
                functor
                for functor, _ in _all_actions(agent.bdi_actions)
                if functor.startswith(".")
            }
        ),
    )
    return info


def _all_actions(actions: Any) -> list[tuple[str, Any]]:
    found: list[tuple[str, Any]] = []
    while actions is not None:
        found.extend(actions.actions.keys())
        found.extend((functor, None) for functor in actions.variadic_actions)
        actions = actions.parent
    return found


def _literal(text: Any, what: str) -> asp.Literal:
    if not isinstance(text, str) or not text.strip():
        raise json_error(aioweb.HTTPBadRequest, f"Write the {what}")
    text = text.strip()
    if text.endswith("."):
        text = text[:-1]
    if text.startswith(("!", "+", "-")):
        text = text.lstrip("+-!")
    try:
        functor, args = parse_literal(text)
        literal = asp.Literal(functor, as_agentspeak_term(args))
    except ValueError as error:
        raise json_error(aioweb.HTTPBadRequest, f"Invalid {what}: {error}") from None
    if not literal.is_ground({}):
        raise json_error(
            aioweb.HTTPBadRequest, f"The {what} cannot have variables: {text}"
        )
    return literal


class BDIWebExtension(WebExtension):
    """The BDI inspector: beliefs, plans, intentions and the trace of the reasoning."""

    def __init__(self) -> None:
        from spade_bdi import __version__

        super().__init__(
            "bdi",
            "BDI",
            icon="brain",
            static_path=STATIC_PATH,
            module="bdi.js",
            version=__version__,
        )

    def routes(self, router: aioweb.UrlDispatcher) -> None:
        router.add_get("/spade/api/bdi", self.get_state)
        router.add_get("/spade/api/bdi/source", self.get_source)
        router.add_post("/spade/api/bdi/beliefs", self.add_belief)
        router.add_post("/spade/api/bdi/beliefs/remove", self.remove_belief)
        router.add_post("/spade/api/bdi/goals", self.achieve)
        router.add_post("/spade/api/bdi/{state:pause|resume}", self.set_state)
        router.add_post("/spade/api/bdi/step", self.step)
        router.add_post("/spade/api/bdi/reload", self.reload)

    def _bdi(self) -> Any:
        agent = self.agent
        if agent is None or getattr(agent, "bdi_agent", None) is None:
            raise json_error(aioweb.HTTPConflict, "The agent has no AgentSpeak program")
        return agent.bdi_agent

    def _call(self, trigger: asp.Trigger, goal_type: asp.GoalType, term: Any) -> None:
        require_alive(self.agent)  # type: ignore[arg-type]
        bdi = self._bdi()
        try:
            bdi.call(trigger, goal_type, term, asp_runtime.Intention())
        except asp.AslError as error:
            raise json_error(aioweb.HTTPConflict, str(error)) from None
        behaviour = getattr(self.agent, "bdi", None)
        if hasattr(behaviour, "wake"):
            behaviour.wake()  # run the new intention now, not after the idle sleep

    async def get_state(self, request: aioweb.Request) -> aioweb.Response:
        return json_response(bdi_info(self.agent))

    async def get_source(self, request: aioweb.Request) -> aioweb.Response:
        agent: Any = self.agent
        return json_response({"file": agent.asl_file, "source": agent.asl_source})

    @action
    async def add_belief(self, request: aioweb.Request) -> aioweb.Response:
        data = await json_body(request)
        belief = _literal(data.get("belief"), "belief").with_annotation(PERCEPT)
        self._call(asp.Trigger.addition, asp.GoalType.belief, belief)
        return json_response({"belief": literal_text(belief)})

    @action
    async def remove_belief(self, request: aioweb.Request) -> aioweb.Response:
        data = await json_body(request)
        bdi = self._bdi()
        belief = _literal(data.get("belief"), "belief")
        # the belief with any annotation (e.g. its source)
        for candidate in list(bdi.beliefs.get(belief.literal_group(), ())):
            if literal_text(candidate) == literal_text(belief):
                self._call(asp.Trigger.removal, asp.GoalType.belief, candidate)
                return json_response({"belief": literal_text(belief)})
        raise json_error(aioweb.HTTPNotFound, f"No belief {literal_text(belief)}")

    @action
    async def achieve(self, request: aioweb.Request) -> aioweb.Response:
        data = await json_body(request)
        goal = _literal(data.get("goal"), "goal")
        self._call(asp.Trigger.addition, asp.GoalType.achievement, goal)
        return json_response({"goal": literal_text(goal)})

    @action
    async def set_state(self, request: aioweb.Request) -> aioweb.Response:
        agent: Any = self.agent
        self._bdi()
        if request.match_info["state"] == "pause":
            agent.pause_bdi()
        else:
            agent.resume_bdi()
        return json_response({"enabled": bool(agent.bdi_enabled)})

    @action
    async def step(self, request: aioweb.Request) -> aioweb.Response:
        agent: Any = self.agent
        require_alive(agent)
        self._bdi()
        try:
            ran = await agent.step_bdi()
        except RuntimeError as error:
            raise json_error(aioweb.HTTPConflict, str(error)) from None
        return json_response({"ran": ran, "cycles": agent.bdi_agent.cycles})

    @action
    async def reload(self, request: aioweb.Request) -> aioweb.Response:
        from spade_bdi.bdi import AslProgramError

        agent: Any = self.agent
        data = await json_body(request)
        keep_beliefs = data.get("keep_beliefs", True)
        if not isinstance(keep_beliefs, bool):
            raise json_error(
                aioweb.HTTPBadRequest, "keep_beliefs must be true or false"
            )
        try:
            agent.reload_asl(keep_beliefs=keep_beliefs)
        except AslProgramError as error:
            raise aioweb.HTTPUnprocessableEntity(
                text=json.dumps(
                    {
                        "error": str(error),
                        "problems": error.problems,
                        "source": error.source,
                    }
                ),
                content_type="application/json",
            ) from None
        except (FileNotFoundError, RuntimeError) as error:
            raise json_error(aioweb.HTTPConflict, str(error)) from None
        return json_response({"file": agent.asl_file, "keep_beliefs": keep_beliefs})
