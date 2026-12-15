# Changelog

All the changes of each version, in detail. The [history](HISTORY.md) summarizes them. The changes before 0.4.0 are
only in the history.

## [Unreleased]

### Added

- `add_belief(name, *args)` adds a belief and keeps the others with the same name (`+name(...)`).
- `update_belief(name, *args, key=None)` replaces the beliefs with the same name and number of arguments
  (`-+name(...)`); with `key=n`, only those whose first `n` arguments are the same (one element of a set).
- Getting started: the four ways to change beliefs, and the pattern for a plan that goes on while a belief holds
  (a goal that checks it, `!!` to loop without growing the intention stack).

### Changed

- `set_belief()` is documented as `update_belief()`: it still replaces, as in 0.4.0.

## [0.4.0] - 2026-12-11

### Added

- **BDI inspector** in the web interface of the agent (with SPADE 4.3 or later): beliefs, intentions, plans, the
  program and a live trace of the reasoning; add and remove beliefs, achieve goals, pause and resume the reasoning.
  New example `examples/web_inspector`.
- The reasoning is published as events of the agent (`bdi.*`): beliefs, goals, chosen plans, actions and finished or
  failed intentions, with the lines of the program. `BDIAgent(..., trace=False)` disables it.
- **Step-by-step reasoning and reloading the program**, from the inspector and from code: `await agent.step_bdi()`
  runs one reasoning cycle while paused, and `agent.reload_asl(keep_beliefs=True)` loads the program again after
  editing it, keeping the beliefs. A program with errors raises `AslProgramError` (a subclass of
  `agentspeak.AggregatedError`) with the line of each problem; when reloading, the agent goes on with the program it
  had.
- `set_beliefs(name, values)` replaces a belief with several values at once: unchanged values generate no event.
- `BDIBehaviour.wake()` and `BDIBehaviour.is_idle()`.
- The examples start their agents together, at a barrier (`spade.start_agents(agents, barrier=True)`, SPADE 4.3): a
  BDI agent at a barrier does not reason until all the agents have started. New example `examples/send_achieve_param`
  (an `achieve` with several parameters).

### Changed

- An idle agent no longer busy-loops: the cycle sleeps until a belief changes, a message arrives or a `.wait` ends
  (at most `BDIBehaviour.IDLE_MAX_SLEEP`, 0.1 s). 50 idle agents went from a full CPU core to about 1 %.
- A failed intention (a subgoal without plan, a test goal without belief or a failed action) or an achievement goal
  without plan is dropped and logged, and the agent goes on reasoning: before, it stopped the BDI behaviour.
- The source lines of subgoals and belief removals are kept, so errors and the inspector point to the right line.
- `set_belief()` and `remove_belief()` accept lists and tuples, which become AgentSpeak lists: before, they stopped
  the BDI behaviour.
- Requires Python 3.11 or later.
- The documentation moves to MkDocs and is published at <https://spadeagents.eu/docs/spade_bdi/> (no longer on Read
  the Docs).

### Fixed

- `set_belief()` called several times in the same cycle: all the values were kept and every call queued a removal of
  every older value. Now only the last value remains.
- `remove_belief()` only removed the beliefs set from Python, not those written in the program or told by other
  agents.
