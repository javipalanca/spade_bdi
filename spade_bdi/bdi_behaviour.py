import asyncio
from collections import deque

import agentspeak as asp
from loguru import logger
from spade.behaviour import CyclicBehaviour
from spade.message import Message

from spade_bdi.utils import as_agentspeak_term, parse_literal

PERCEPT_TAG = frozenset([asp.Literal("source", (asp.Literal("percept"),))])


class BeliefNotInitiated(Exception):
    pass


class BDIBehaviour(CyclicBehaviour):
    def add_actions(self):
        @self.agent.bdi_actions.add(".send", 3)
        def _send(agent, term, intention):
            receivers = asp.grounded(term.args[0], intention.scope)
            if isinstance(receivers, str) or isinstance(receivers, asp.Literal):
                receivers = (receivers,)
            ilf = asp.grounded(term.args[1], intention.scope)
            if not asp.is_atom(ilf):
                return
            ilf_type = ilf.functor
            mdata = {
                "performative": "BDI",
                "ilf_type": ilf_type,
            }
            for receiver in receivers:
                body = asp.asl_str(asp.freeze(term.args[2], intention.scope, {}))
                msg = Message(to=str(receiver), body=body, metadata=mdata)
                self.agent.submit(self.send(msg))
            yield

    def set_belief(self, name: str, *args):
        """Set an agent's belief. If it already exists, updates it."""
        new_args = ()
        for x in args:
            if isinstance(x, str):
                new_args += (asp.Literal(x),)
            else:
                new_args += (x,)
        term = asp.Literal(name, tuple(new_args), PERCEPT_TAG)
        found = False
        for belief in list(self.agent.bdi_agent.beliefs[term.literal_group()]):
            if asp.unifies(term, belief):
                found = True
            else:
                self.agent.bdi_intention_buffer.append(
                    (
                        asp.Trigger.removal,
                        asp.GoalType.belief,
                        belief,
                        asp.runtime.Intention(),
                    )
                )
        if not found:
            self.agent.bdi_intention_buffer.append(
                (
                    asp.Trigger.addition,
                    asp.GoalType.belief,
                    term,
                    asp.runtime.Intention(),
                )
            )

    def remove_belief(self, name: str, *args):
        """Remove an existing agent's belief."""
        new_args = ()
        for x in args:
            if isinstance(x, str):
                new_args += (asp.Literal(x),)
            else:
                new_args += (x,)
        term = asp.Literal(name, tuple(new_args), PERCEPT_TAG)
        self.agent.bdi_intention_buffer.append(
            (
                asp.Trigger.removal,
                asp.GoalType.belief,
                term,
                asp.runtime.Intention(),
            )
        )

    def get_belief(self, key: str, source=False):
        """Get an agent's existing belief. The first belief matching
        <key> is returned. Keep <source> False to strip source."""
        belief = self._find_belief(key)
        if belief is not None:
            return self._remove_source(str(belief), source)
        return None

    def _find_belief(self, key):
        key = str(key)
        for beliefs in self.agent.bdi_agent.beliefs:
            if beliefs[0] == key:
                if len(self.agent.bdi_agent.beliefs[beliefs]) == 0:
                    raise BeliefNotInitiated(key)
                return next(iter(self.agent.bdi_agent.beliefs[beliefs]))
        return None

    @staticmethod
    def _remove_source(belief, source):
        if "[source" in belief and not source:
            if ")[source" in belief:
                belief = belief.split(")[source")[0] + ")"
            else:
                belief = belief.split("[source")[0]
        return belief.replace('"', "")

    def get_belief_value(self, key: str):
        """Get an agent's existing value or values of the <key> belief. The first belief matching
        <key> is returned"""
        belief = self._find_belief(key)
        if belief is not None:
            return tuple(asp.asl_str(arg) for arg in belief.args)
        return None

    def get_beliefs(self, source=False):
        """Get agent's beliefs.Keep <source> False to strip source."""
        belief_list = []
        for beliefs in self.agent.bdi_agent.beliefs:
            try:
                raw_belief = str(list(self.agent.bdi_agent.beliefs[beliefs])[0])
                raw_belief = self._remove_source(raw_belief, source)
                belief_list.append(raw_belief)
            except IndexError:
                pass
        return belief_list

    def print_beliefs(self, source=False):
        """Print agent's beliefs.Keep <source> False to strip source."""
        for beliefs in self.agent.bdi_agent.beliefs.values():
            for belief in beliefs:
                print(self._remove_source(str(belief), source))

    async def _ask_how(self, term):
        sender = next(
            (
                annotation.args[0].functor
                for annotation in term.annots
                if annotation.functor == "source" and annotation.args
            ),
            None,
        )
        if not sender:
            raise ValueError("askHow requires a sender")

        request = term.args[0].strip()
        trigger = None
        goal_type = None
        if request.startswith(("+", "-")):
            trigger = asp.Trigger(request[0])
            request = request[1:]
            if request.startswith(("!", "?")):
                goal_type = asp.GoalType(request[0])
                request = request[1:]
            else:
                goal_type = asp.GoalType.belief

        functor, args = parse_literal(request)
        arity = len(args) if trigger is not None or "(" in request else None
        plans = [
            plan
            for (
                plan_trigger, plan_goal, plan_functor, plan_arity
            ), group in self.agent.bdi_agent.plans.items()
            if plan_functor == functor
            and (trigger is None or plan_trigger == trigger)
            and (goal_type is None or plan_goal == goal_type)
            and (arity is None or plan_arity == arity)
            for plan in group
        ]
        if not plans:
            logger.warning("No plans match askHow request from {}: {}", sender, request)
            return

        for plan in plans:
            source = getattr(plan, "_spade_bdi_source", None)
            if source is None:
                logger.error(
                    "Cannot send plan {} to {}: source unavailable", plan.name(), sender
                )
                continue
            reply = Message(
                to=sender,
                body=source,
                metadata={"performative": "BDI", "ilf_type": "tellHow"},
            )
            try:
                await self.send(reply)
            except OSError as exc:
                logger.error("Failed to send plan to {}: {}", sender, exc)

    def _handle_message(self, msg):
        ilf_type = msg.get_metadata("ilf_type")
        if ilf_type == "tell":
            goal_type = asp.GoalType.belief
            trigger = asp.Trigger.addition
        elif ilf_type == "untell":
            goal_type = asp.GoalType.belief
            trigger = asp.Trigger.removal
        elif ilf_type == "achieve":
            goal_type = asp.GoalType.achievement
            trigger = asp.Trigger.addition
        elif ilf_type == "unachieve":
            goal_type = asp.GoalType.achievement
            trigger = asp.Trigger.removal
        elif ilf_type == "tellHow":
            goal_type = asp.GoalType.tellHow
            trigger = asp.Trigger.addition
        elif ilf_type == "untellHow":
            goal_type = asp.GoalType.tellHow
            trigger = asp.Trigger.removal
        elif ilf_type == "askHow":
            goal_type = asp.GoalType.askHow
            trigger = asp.Trigger.addition
        else:
            raise ValueError(f"Unknown illocutionary force: {ilf_type}")

        if not isinstance(msg.body, str):
            raise ValueError("Message body must be a string")
        intention = asp.runtime.Intention()

        if ilf_type in ["tellHow", "untellHow", "askHow"]:
            message = asp.Literal("plain_text", (msg.body,), frozenset())
        else:
            functor, args = parse_literal(msg.body)
            message = asp.Literal(functor, as_agentspeak_term(args))

        message = asp.freeze(message, intention.scope, {})
        tagged_message = message.with_annotation(
            asp.Literal("source", (asp.Literal(str(msg.sender)),))
        )
        self.agent.bdi_intention_buffer.append(
            (trigger, goal_type, tagged_message, intention)
        )
        return intention

    async def run(self):
        """Run one reasoning cycle."""
        if not self.agent.bdi_enabled:
            await asyncio.sleep(0.1)
            return

        msg = await self.receive(timeout=0)
        message_intention = None
        if msg:
            try:
                message_intention = self._handle_message(msg)
            except ValueError as exc:
                logger.warning("Rejected BDI message from {}: {}", msg.sender, exc)

        if self.agent.bdi_intention_buffer:
            temp_intentions = deque(self.agent.bdi_intention_buffer)
            for trigger, goal_type, term, intention in temp_intentions:
                try:
                    if (
                        goal_type == asp.GoalType.askHow
                        and intention is message_intention
                    ):
                        await self._ask_how(term)
                    elif (
                        goal_type == asp.GoalType.tellHow
                        and trigger == asp.Trigger.addition
                        and intention is message_intention
                    ):
                        previous_plans = {
                            plan
                            for group in self.agent.bdi_agent.plans.values()
                            for plan in group
                        }
                        self.agent.bdi_agent.call(trigger, goal_type, term, intention)
                        for group in self.agent.bdi_agent.plans.values():
                            for plan in group:
                                if plan not in previous_plans:
                                    plan._spade_bdi_source = term.args[0]
                    else:
                        self.agent.bdi_agent.call(trigger, goal_type, term, intention)
                except (asp.AslError, asp.AggregatedError) as exc:
                    if intention is not message_intention:
                        raise
                    logger.warning("Rejected BDI message from {}: {}", msg.sender, exc)
                except ValueError as exc:
                    if (
                        intention is not message_intention
                        or goal_type not in (asp.GoalType.tellHow, asp.GoalType.askHow)
                    ):
                        raise
                    logger.warning("Rejected BDI message from {}: {}", msg.sender, exc)
                except (
                    AttributeError,
                    IndexError,
                    KeyError,
                    StopIteration,
                    TypeError,
                    UnboundLocalError,
                ) as exc:
                    if (
                        intention is not message_intention
                        or goal_type != asp.GoalType.tellHow
                    ):
                        raise
                    logger.warning(
                        "Rejected BDI message from {}: {}: {}",
                        msg.sender,
                        type(exc).__name__,
                        exc,
                    )
                self.agent.bdi_intention_buffer.popleft()

        self.agent.bdi_agent.step()
