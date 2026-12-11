# History

## Unreleased

- BDI inspector in the web interface of the agent (with SPADE 4.3 or later):
  beliefs, intentions, plans, the program and a live trace of the reasoning;
  add and remove beliefs, achieve goals, pause and resume the reasoning.
- The reasoning is published as events of the agent (`bdi.*`): beliefs, goals,
  chosen plans, actions and finished or failed intentions, with the lines of the
  program. `BDIAgent(..., trace=False)` disables it.
- The source lines of subgoals and belief removals are kept, so errors and the
  inspector point to the right line.
- New example `examples/web_inspector`.
- Step-by-step reasoning and reloading the program, from the inspector and from code:
  `await agent.step_bdi()` runs one reasoning cycle while paused, and
  `agent.reload_asl(keep_beliefs=True)` loads the program again after editing it,
  keeping the beliefs. A program with errors raises `AslProgramError` (a subclass of
  `agentspeak.AggregatedError`) with the line of each problem; when reloading, the agent
  goes on with the program it had.
- A failed intention (a subgoal without plan, a test goal without belief or a failed
  action) or an achievement goal without plan is dropped and logged, and the agent goes
  on reasoning: before, it stopped the BDI behaviour.
- An idle agent no longer busy-loops: the cycle sleeps until a belief changes, a message
  arrives or a `.wait` ends (at most `BDIBehaviour.IDLE_MAX_SLEEP`, 0.1 s). 50 idle
  agents went from a full CPU core to about 1 %. New `BDIBehaviour.wake()` and
  `BDIBehaviour.is_idle()`.
- Fixed `set_belief()` called several times in the same cycle: all the values were kept
  and every call queued a removal of every older value. Now only the last value remains.
- New `set_beliefs(name, values)` to replace a belief with several values at once:
  unchanged values generate no event.
- The examples start their agents together, at a barrier (`spade.start_agents(agents, barrier=True)`, SPADE 4.3):
  a BDI agent at a barrier does not reason until all the agents have started.
- Fixed `remove_belief()`: it only removed the beliefs set from Python, not those
  written in the program or told by other agents.
- `set_belief()` and `remove_belief()` accept lists and tuples, which become
  AgentSpeak lists: before, they stopped the BDI behaviour.
- Requires Python 3.11 or later.
- The documentation moves to MkDocs and is published at
  <https://spadeagents.eu/docs/spade_bdi/> (no longer on Read the Docs).

## 0.3.4 (2026-11-29)

- Fixed message parsing for quoted strings, escaped characters, lists and nested
  AgentSpeak terms.
- Reject malformed messages and unknown illocutions without stopping the BDI
  behaviour.
- Fixed `askHow` plan selection and sharing without modifying global
  AgentSpeak runtime methods. Plans received via `tellHow` can be shared.
- Fixed `get_belief_value` for arguments containing commas or nested terms.
- Fixed package metadata to allow all Python 3.14 patch versions.
- Fixed missing async database dependencies in fresh SPADE installations.
- Pinned GitHub Actions to immutable commits.

Compatibility notes:

- `parse_literal` now returns an empty tuple instead of an empty string for
  predicates without arguments, and raises `ValueError` for malformed input.
- `get_belief_value` now preserves each argument as a single string and
  returns an empty tuple for a belief without arguments.
- `askHow` matches exact functor names; event requests also restrict the
  trigger, goal type and arity.

## 0.3.3 (2026-07-21)

- Updated to SPADE 4.1.4
- Updated and optimized dependencies
- Migration to UV
- Added CI pipelines for GH Actions

## 0.3.2 (2025-03-01)

- Updated to SPADE 4.0.1
- Updated dependencies
- License changed to MIT

## 0.3.1 (2024-01-06)

- Added new examples
- Added documentation
- Updated to SPADE 3.3.2

## 0.3.0 (2023-06-13)

- Updated to SPADE 3.3.0.

## 0.2.2 (2022-06-03)

- Added exception when belief is not initialized.
- Improved examples.
- Improved documentation.

## 0.2.1 (2020-04-13)

- Fixed a bug when updating beliefs.
- Upgraded spade version to 3.1.4.

## 0.2.0 (2020-02-24)

- Created add_custom_actions method.
- Added example for actions.
- Improved documentation.
- Added some helpers like pause_bdi, resume_bdi.
- Now the asl file in the constructor is mandatory.

## 0.1.4 (2019-07-10)

- Allow to send messages to JIDs stored as beliefs.

## 0.1.3 (2019-07-08)

- Allow .send to a list of receivers.
- Allow to receive messages with lists of lists.
- Fixed readme.

## 0.1.1 (2019-06-18)

- Moved from pyson to python-agentspeak
- Added some helpers like pause_bdi, resume_bdi.
- Now the asl file in the constructor is mandatory.
- Allow to send tell messages with no args.
- Allow sending messages with variables.
- Extended the examples.

## 0.1.0 (2019-03-09)

- First release on PyPI.
