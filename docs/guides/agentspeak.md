# The AgentSpeak language

AgentSpeak is a logic programming language based on the Belief-Desire-Intention (BDI) model. SPADE-BDI runs it with
the [`agentspeak`](https://github.com/niklasf/python-agentspeak) package, a Python implementation of the language of
[Jason](https://jason-lang.github.io/). The BDI model is described in:

> Rao, A. S., & Georgeff, M. P. (1995). [BDI agents: From theory to practice](https://cdn.aaai.org/ICMAS/1995/ICMAS95-042.pdf).
> ICMAS.

This page is an overview of its syntax and semantics: how beliefs, goals and plans are written and used.

## Basic semantics

- **Beliefs** are the knowledge of the agent about the world, itself and other agents. They are written as
  predicates: `is_hot(temperature)` is the belief that the temperature is hot.
- **Goals** are the states that the agent wants to bring about. `!find_shade` is the goal to find shade.
- **Plans** are the sequences of steps that the agent runs to achieve its goals or to react to changes of its beliefs.
  The steps are actions, which change the beliefs and goals of the agent or interact with its environment, and
  subgoals.

## Syntax

| Element | Syntax | Example |
| --- | --- | --- |
| Belief | `belief(arguments)` | `is_sunny(true)`, `temperature(25)` |
| Goal | `!goal(arguments)` | `!find_shelter` |
| Plan | `TriggeringEvent : Context <- Body.` | `+is_raining : is_outside <- !find_umbrella.` |
| Action | `.action(arguments)` | `.print("Hello world")` |
| Message | `.send(receiver, illocution, content)` | `.send(agentB, tell, is_sunny(true))` |
| Comment | `// comment` | `// This is a comment` |

A plan has three parts:

- The **triggering event** that starts it: the addition (`+`) or removal (`-`) of a belief or a goal.
- The **context**: a condition that must hold for the plan to be applicable.
- The **body**: the actions and subgoals to run, separated by `;`.

Actions are defined by the language (such as `.print`), by SPADE-BDI (such as [`.send`](communication.md)) or by you
([custom actions](custom-actions.md)).

## Beliefs, goals and plans of an agent

An agent is defined by its initial beliefs, its initial goals and its plans. Beliefs:

```text
is_sunny.
temperature(high).
```

The agent believes that it is sunny and that the temperature is high. Goals:

```text
!stay_cool.
!drink_water.
```

The agent wants to stay cool and to drink water. And plans: a plan is a rule that says what to do in a context.

```text
+!stay_cool : is_sunny & temperature(high) <-
    !find_shade;
    !drink_water.
```

To achieve the goal `stay_cool`, if it is sunny and the temperature is high (`is_sunny & temperature(high)`), the
agent achieves the goals `!find_shade` and `!drink_water`, one after the other.

A plan may have a name, set with a tag that begins with `@`:

```text
@my_custom_plan
+!stay_cool : is_sunny & temperature(high) <-
    !find_shade;
    !drink_water.
```

The initial beliefs and goals of an agent drive its behaviour through its plans: design them carefully.

## Variables

Variables start with an uppercase letter, which distinguishes them from atoms and predicates: `Location`, `Temp`,
`X`. A variable gets a value when a belief, an event or a context unifies with a pattern that has it:

```text
+temperature(Temp) : Temp > 30 <-
    .print("It's hot outside: ", Temp).
```

The plan runs when the agent gets a new `temperature` belief whose value is greater than 30. The context can also
read other beliefs:

```text
+!check_location : location(Current) & Current == office <-
    .print("The agent is in the office").
```

### The `?` operator

`?belief(Variable)` in the body of a plan queries the beliefs of the agent and binds the variable to the value of the
belief. If the agent has the belief `location(office)`:

```text
+!where <-
    ?location(Current);
    .print("I am in ", Current).
```

`?location(Current)` binds `Current` to `office`. If the agent has no `location` belief, the plan fails
(see [failures](plans.md#failures)).

### Changing a belief

`+belief` adds a belief, `-belief` removes it, and `-+belief` replaces the beliefs with the same name and arity:

```text
+!increase <-
    ?counter(X);
    -+counter(X + 1).
```
