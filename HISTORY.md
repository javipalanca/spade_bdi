# History

## Unreleased

- Beliefs as in AgentSpeak: `add_belief()` (`+`, keeps the others), `update_belief()` (`-+`, with `key=n` for one
  element of a set), `remove_belief()` (`-`) and `set_beliefs()` (percepts). `set_belief()` is `update_belief()`.

## 0.4.0 (2026-12-11)

The most important changes; all the details are in the
[changelog](https://github.com/javipalanca/spade_bdi/blob/master/CHANGELOG.md).

- **BDI inspector** in the web interface of the agent (SPADE 4.3 or later): beliefs, intentions, plans, the program
  and a live trace of the reasoning; add and remove beliefs, achieve goals, pause, step by step and reload the
  program.
- The reasoning is published as `bdi.*` events of the agent.
- **Resilient reasoning**: a failed intention is dropped and logged, and the agent goes on (before, the BDI behaviour
  stopped).
- **Idle agents no longer busy-loop**: 50 idle agents went from a full CPU core to about 1 %.
- Beliefs: `set_beliefs()`, and fixes in `set_belief()` and `remove_belief()`.
- The examples start their agents together, at a barrier (SPADE 4.3).
- Requires Python 3.11 or later. The documentation moves to MkDocs, at <https://spadeagents.eu/docs/spade_bdi/>.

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
