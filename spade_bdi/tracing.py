"""
The trace of the reasoning of a BDI agent: its beliefs, goals, plans, intentions
and actions, published as events of the SPADE agent (``agent.events``), and what the
web inspector shows of its mental state.

The AgentSpeak agent is a ``TracedAgent``: a runtime agent of ``agentspeak`` that tells
what it does. Without a ``publish`` function it works as the runtime agent.
"""

import itertools
import re
import weakref
from collections import Counter
from typing import Any, Callable

import agentspeak as asp
from agentspeak import runtime as asp_runtime

Publish = Callable[..., Any]

# the annotation of the beliefs that come from outside (e.g. the web inspector)
PERCEPT = asp.Literal("source", (asp.Literal("percept"),))

# the longest text of a term in an event
MAX_TEXT = 500


def _short(text: str) -> str:
    return text if len(text) <= MAX_TEXT else text[: MAX_TEXT - 1] + "…"


def literal_text(term: Any) -> str:
    """The text of a term, without its annotations (e.g. ``count(3)``)."""
    if isinstance(term, asp.Literal):
        term = asp.Literal(term.functor, term.args)
    try:
        return asp.asl_str(term)
    except Exception:  # pragma: no cover - asl_str works with every term
        return str(term)


def literal_source(term: Any) -> str:
    """Where a belief or goal comes from: ``self``, ``percept`` or a JID."""
    for annotation in getattr(term, "annots", ()) or ():
        if getattr(annotation, "functor", None) == "source" and annotation.args:
            return literal_text(annotation.args[0])
    return "self"


def annotations_text(term: Any) -> list[str]:
    """The annotations of a term, other than its source."""
    return [
        literal_text(annotation)
        for annotation in getattr(term, "annots", ()) or ()
        if getattr(annotation, "functor", None) != "source"
    ]


def event_text(trigger: asp.Trigger, goal_type: asp.GoalType, term: Any) -> str:
    """The AgentSpeak event, e.g. ``+!start`` or ``-count(3)``."""
    return f"{trigger.value}{goal_type.value}{literal_text(term)}"


def plan_event(plan: Any) -> str:
    """The event of a plan, as it is written in the program (if it is known)."""
    written = getattr(plan, "_spade_bdi_event", None)
    if written is not None:
        return written
    return event_text(plan.trigger, plan.goal_type, plan.head)


def plan_label(plan: Any) -> str | None:
    if plan.annotation is None:
        return None
    return literal_text(plan.annotation)


def plan_context(plan: Any) -> str:
    """The context of a plan, as it is written in the program (if it is known)."""
    context = getattr(plan, "_spade_bdi_context", None)
    if context is not None:
        return context
    if isinstance(plan.context, asp_runtime.TrueQuery):
        return "true"
    text = str(plan.context)
    return text if " object at 0x" not in text else "…"


def instruction_line(intention: Any) -> int | None:
    instruction = getattr(intention, "instr", None)
    location = getattr(instruction, "loc", None)
    return getattr(location, "lineno", None)


def error_text(error: BaseException) -> str:
    """Why something failed (the runtime wraps its errors in an ``AggregatedError``)."""
    if isinstance(error, asp.AggregatedError) and error.__context__ is not None:
        error = error.__context__
    text = str(error) or type(error).__name__
    if not isinstance(error, asp.AslError):
        text = f"{type(error).__name__}: {text}"
    return _short(text)


def _instructions(first: Any) -> list[Any]:
    """The instructions of a plan body, in order (following both branches)."""
    found, seen, pending = [], set(), [first]
    while pending:
        instruction = pending.pop()
        while instruction is not None and id(instruction) not in seen:
            seen.add(id(instruction))
            found.append(instruction)
            if instruction.failure is not None:
                pending.append(instruction.failure)
            instruction = instruction.success
    return found


def _pattern(instruction: Any) -> "re.Pattern[str] | None":
    """What an instruction without location looks like in the program."""
    f = instruction.f
    func = getattr(f, "func", None)
    args = getattr(f, "args", ())
    name = getattr(func, "__name__", "")
    if name in ("call", "call_delayed") and len(args) >= 3:
        functor = getattr(args[2], "functor", None)
        bang = "!!" if name == "call_delayed" else "!"
        if functor:
            return re.compile(rf"(?<![!\w]){re.escape(bang)}\s*{re.escape(functor)}\b")
    if name == "remove_belief" and args:
        functor = getattr(args[0], "functor", None)
        if functor:
            return re.compile(rf"-\+?\s*{re.escape(functor)}\b")
    return None


def locate_instructions(plan: Any, lines: list[str], start: int, end: int) -> None:
    """
    Gives a source location to the instructions of a plan that have none (the runtime
    does not keep it for subgoals and belief removals), looking for them in the lines
    of the plan (``start`` to ``end``, counted from 1).
    """
    filename = "<asl>"
    line = start
    for instruction in _instructions(plan.body):
        location = instruction.loc
        if location is not None:
            filename = location.filename
            line = max(line, location.lineno)
            continue
        pattern = _pattern(instruction)
        if pattern is None:
            continue
        for number in range(line, min(end, len(lines)) + 1):
            match = pattern.search(lines[number - 1])
            if match:
                instruction.loc = asp.SourceLocation(
                    filename, number, match.start(), match.end(), lines[number - 1]
                )
                line = number
                break


def _grounded_text(term: Any, intention: Any) -> str:
    try:
        return literal_text(asp.freeze(term, intention.scope, {}))
    except Exception:
        return literal_text(term)


def _traced_action(functor: str, impl: Callable[..., Any]) -> Callable[..., Any]:
    def traced(agent: Any, term: Any, intention: Any) -> Any:
        if getattr(agent, "publish", None) is not None:
            agent.trace_action(functor, term, intention)
        return impl(agent, term, intention)

    # what the optimizer of agentspeak looks for
    for attribute in ("is_function", "is_procedure"):
        if hasattr(impl, attribute):
            setattr(traced, attribute, getattr(impl, attribute))
    return traced


class TracedActions(asp.Actions):
    """The actions of an agent (``parent``), which tell when they are executed."""

    def lookup(self, functor: str, arity: int) -> Callable[..., Any]:
        impl = super().lookup(functor, arity)
        if not functor.startswith("."):
            return impl
        return _traced_action(functor, impl)


class TracedAgent(asp_runtime.Agent):
    """An AgentSpeak agent that publishes what it does with ``publish(kind, **data)``."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.publish: Publish | None = None
        self.cycles = 0
        self.plan_ids: dict[Any, int] = {}
        self.plan_uses: Counter[int] = Counter()
        self._plan_counter = itertools.count(1)
        self._intention_ids: "weakref.WeakKeyDictionary[Any, int]" = (
            weakref.WeakKeyDictionary()
        )
        self._intention_plans: "weakref.WeakKeyDictionary[Any, Any]" = (
            weakref.WeakKeyDictionary()
        )
        self._intention_events: "weakref.WeakKeyDictionary[Any, str]" = (
            weakref.WeakKeyDictionary()
        )
        self._intention_lines: "weakref.WeakKeyDictionary[Any, int]" = (
            weakref.WeakKeyDictionary()
        )
        self._intention_counter = itertools.count(1)

    # Identifiers

    def number_plans(self) -> None:
        """Gives an identifier to the plans that do not have one."""
        for group in self.plans.values():
            for plan in group:
                if plan not in self.plan_ids:
                    self.plan_ids[plan] = next(self._plan_counter)

    def adopt_intentions(self) -> None:
        """Identifies the intentions that the agent has (e.g. its initial goals)."""
        bodies = {
            id(plan.body): plan for group in self.plans.values() for plan in group
        }
        for stack in self.intentions:
            for intention in stack:
                if intention not in self._intention_ids:
                    self._intention_ids[intention] = next(self._intention_counter)
                    plan = bodies.get(id(intention.instr))
                    if plan is not None:
                        self._intention_plans[intention] = plan
                        self.plan_uses[self.plan_ids.get(plan, 0)] += 1
                        self._intention_events[intention] = event_text(
                            plan.trigger, plan.goal_type, intention.head_term
                        )

    def intention_id(self, intention: Any) -> int | None:
        return self._intention_ids.get(intention)

    def intention_plan(self, intention: Any) -> Any:
        return self._intention_plans.get(intention)

    def intention_event(self, intention: Any) -> str | None:
        return self._intention_events.get(intention)

    def intention_line(self, intention: Any) -> int | None:
        """The line of the last instruction that the intention ran."""
        return self._intention_lines.get(intention)

    def plan_ref(self, plan: Any) -> dict[str, Any] | None:
        if plan is None:
            return None
        return {
            "id": self.plan_ids.get(plan),
            "event": plan_event(plan),
            "label": plan_label(plan),
            "line": getattr(plan, "_spade_bdi_line", None),
        }

    # The reasoning cycle

    def call(
        self,
        trigger: asp.Trigger,
        goal_type: asp.GoalType,
        term: Any,
        calling_intention: Any,
        delayed: bool = False,
    ) -> Any:
        if self.publish is None:
            return super().call(trigger, goal_type, term, calling_intention, delayed)
        if goal_type == asp.GoalType.belief:
            return self._call_belief(trigger, term, calling_intention, delayed)

        try:
            event = event_text(
                trigger, goal_type, asp.freeze(term, calling_intention.scope, {})
            )
        except Exception:
            event = event_text(trigger, goal_type, term)
        parent = self.intention_id(calling_intention)
        if goal_type in (asp.GoalType.tellHow, asp.GoalType.askHow):
            result = super().call(trigger, goal_type, term, calling_intention, delayed)
            self.number_plans()
            self._publish(
                "bdi.plans",
                event=_short(event),
                source=literal_source(term),
                plans=sum(len(group) for group in self.plans.values()),
            )
            return result
        if goal_type == asp.GoalType.achievement:
            self._publish(
                "bdi.goal",
                event=_short(event),
                goal=_short(literal_text(term)),
                trigger=trigger.value,
                source=literal_source(term),
                parent=parent,
                line=instruction_line(calling_intention),
            )
        try:
            result = super().call(trigger, goal_type, term, calling_intention, delayed)
        except asp.AslError as error:
            self._publish(
                "bdi.goal.failed",
                event=_short(event),
                error=error_text(error),
                parent=parent,
                line=instruction_line(calling_intention),
            )
            raise
        self._adopt_new(event, parent)
        return result

    def _call_belief(
        self, trigger: asp.Trigger, term: Any, calling_intention: Any, delayed: bool
    ) -> Any:
        try:
            group = asp.evaluate(term, calling_intention.scope).literal_group()
        except Exception:
            group = None
        before = set(self.beliefs.get(group, ())) if group else set()
        result = super().call(
            trigger, asp.GoalType.belief, term, calling_intention, delayed
        )
        after = set(self.beliefs.get(group, ())) if group else set()
        parent = self.intention_id(calling_intention)
        line = instruction_line(calling_intention)
        for belief in before - after:
            self._publish_belief("bdi.belief.removed", belief, parent, line)
        for belief in after - before:
            self._publish_belief("bdi.belief.added", belief, parent, line)
        self._adopt_new(
            event_text(trigger, asp.GoalType.belief, term) if after != before else None,
            parent,
        )
        return result

    def _publish_belief(
        self, kind: str, belief: Any, parent: int | None, line: int | None
    ) -> None:
        self._publish(
            kind,
            belief=_short(literal_text(belief)),
            functor=belief.functor,
            arity=len(belief.args),
            source=literal_source(belief),
            annotations=annotations_text(belief),
            parent=parent,
            line=line,
        )

    def _adopt_new(self, event: str | None, parent: int | None) -> None:
        """Publishes the intentions created by the last event (the plans it chose)."""
        if not self.intentions:
            return
        bodies = None
        for stack in self.intentions:
            if not stack or stack[-1] in self._intention_ids:
                continue
            intention = stack[-1]
            number = next(self._intention_counter)
            self._intention_ids[intention] = number
            if bodies is None:
                bodies = {
                    id(plan.body): plan
                    for group in self.plans.values()
                    for plan in group
                }
            plan = bodies.get(id(intention.instr))
            intention_event = event
            if plan is not None:
                self._intention_plans[intention] = plan
                self.plan_uses[self.plan_ids.get(plan, 0)] += 1
                intention_event = event_text(
                    plan.trigger, plan.goal_type, intention.head_term
                )
            if intention_event is not None:
                self._intention_events[intention] = intention_event
            self._publish(
                "bdi.plan.selected",
                intention=number,
                parent=parent if len(stack) > 1 else None,
                event=_short(intention_event or ""),
                plan=self.plan_ref(plan),
                context=_short(plan_context(plan)) if plan is not None else None,
            )

    def _running(self) -> Any:
        """The intention that the next step runs (as ``step()`` chooses it)."""
        for stack in self.intentions:
            if not stack:
                continue
            intention = stack[-1]
            if intention.waiter is not None and not intention.waiter.poll(self.env):
                continue
            return intention
        return None

    def step(self) -> bool:
        if self.publish is None:
            # not traced (no event bus): only the count of reasoning steps
            result = bool(super().step())
            if result:
                self.cycles += 1
            return result
        intention = self._running()
        finishing = intention is not None and not intention.instr
        line = instruction_line(intention)
        if line is not None:
            self._intention_lines[intention] = line
        try:
            result = super().step()
        except Exception as error:
            self._publish(
                "bdi.intention.failed",
                intention=self.intention_id(intention),
                event=self.intention_event(intention),
                plan=self.plan_ref(self.intention_plan(intention)),
                line=line,
                error=error_text(error),
            )
            raise
        if result:
            self.cycles += 1
        if finishing and intention is not None:
            self._publish(
                "bdi.intention.finished",
                intention=self.intention_id(intention),
                event=self.intention_event(intention),
                plan=self.plan_ref(self.intention_plan(intention)),
            )
        return bool(result)

    def trace_action(self, functor: str, term: Any, intention: Any) -> None:
        args = [_short(_grounded_text(arg, intention)) for arg in term.args]
        data: dict[str, Any] = {
            "action": functor,
            "args": args,
            "intention": self.intention_id(intention),
            "line": instruction_line(intention),
        }
        if functor == ".print":
            memo: dict[Any, Any] = {}
            try:
                data["text"] = _short(
                    " ".join(
                        asp.asl_str(asp.freeze(arg, intention.scope, memo))
                        for arg in term.args
                    )
                )
            except Exception:
                data["text"] = " ".join(args)
        self._publish("bdi.action", **data)

    def _publish(self, kind: str, **data: Any) -> None:
        if self.publish is not None:
            self.publish(kind, **data)
