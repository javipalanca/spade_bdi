# Plans

Plans define how an agent reacts to events: changes of its beliefs, and the goals it adopts. This page explains the
structure of a plan and how to write them.

## Syntax

A plan has a triggering event, an optional context and a body:

```text
TriggeringEvent : Context <- Body.
```

- **Triggering event**: what starts the plan. The addition or removal of a belief (`+belief`, `-belief`), or the
  adoption of a goal (`+!goal`).
- **Context**: a condition that must be true for the plan to be applicable, written as a logical expression. Without
  a context, the plan is always applicable.
- **Body**: the steps that the agent runs, separated by `;`.
- **Tag** (optional): before the triggering event, a tag that begins with `@` names the plan.

## A basic plan

An agent that reacts to a high temperature:

```text
@refresh_plan
+temperature(high) : is_outside <-
    !move_to_shade;
    !drink_water.
```

`+temperature(high)` is the triggering event: the agent gets the belief that the temperature is high. The context
`is_outside` checks that the agent is outside. Then the agent achieves the goals `move_to_shade` and `drink_water`, one
after the other.

## Alternative plans

An event may have several plans. The agent chooses the first one, in the order of the program, whose context holds:

```text
+!travel(Destination) : car_is_functional <-
    .drive(car, Destination).

+!travel(Destination) : not car_is_functional <-
    .call_taxi(Destination).
```

There are two plans for the goal `!travel(Destination)`: the agent drives if its car works, and calls a taxi if it
doesn't. If no plan is applicable, the goal fails.

## Failures

A plan fails when a step fails: a subgoal without an applicable plan, a test goal (`?belief`) without a matching
belief, or an action that fails. Then its whole intention fails: the agent drops it, logs a warning and goes on with
its other intentions. The [BDI inspector](inspector.md) shows the failed intentions, with the line and the error.

Recovery plans (`-!goal`) are not supported yet by the AgentSpeak runtime: write alternative plans whose contexts
cover the cases where a plan can't be applied.

## Loops

A plan can achieve its own goal again to repeat itself:

```text
+!count : counter(X) & X < 10 <-
    -+counter(X + 1);
    !count.

+!count <-
    .print("Done").
```

## Good practices

- **Modularity**: each plan has a single, clear purpose.
- **Reusability**: write plans that can be used in different situations.
- **Readability**: AgentSpeak is declarative, so write plans that are easy to understand.
- **Failures**: consider what happens when a plan can't be applied, and write alternative plans for those cases.
