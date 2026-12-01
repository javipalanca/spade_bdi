=======
History
=======

Unreleased
----------
* The reasoning cycle no longer stops on plan failures: a failed test goal, a failing or
  crashing internal action, or an achievement goal with no applicable plan drops that
  intention (or event) with a warning, and the agent keeps reasoning. It used to kill the
  whole BDI behaviour.
* An idle agent no longer busy-loops: the cycle sleeps until a belief changes, a message
  arrives or a ``.wait`` deadline is due (at most ``BDIBehaviour.IDLE_MAX_SLEEP``, 0.1 s).
  50 idle agents went from a full CPU core (~570 000 ``step()`` calls per second) to ~1 %.
  New ``BDIBehaviour.wake()`` and ``BDIBehaviour.is_idle()``.
* Fixed ``set_belief`` called several times in the same cycle: all the values were kept
  (``health(90)`` and ``health(80)``) and every call queued a removal of every older value
  (k·(k+1) events for k calls). Now only the last value remains and the number of events
  is linear.
* New ``set_beliefs(name, values)`` to replace a multi-valued belief at once (e.g. one
  belief per visible object): unchanged values generate no event.

0.3.4 (2026-11-29)
------------------
* Fixed message parsing for quoted strings, escaped characters, lists and nested
  AgentSpeak terms.
* Reject malformed messages and unknown illocutions without stopping the BDI
  behaviour.
* Fixed ``askHow`` plan selection and sharing without modifying global
  AgentSpeak runtime methods. Plans received via ``tellHow`` can be shared.
* Fixed ``get_belief_value`` for arguments containing commas or nested terms.
* Fixed package metadata to allow all Python 3.14 patch versions.
* Fixed missing async database dependencies in fresh SPADE installations.
* Pinned GitHub Actions to immutable commits.

Compatibility notes:

* ``parse_literal`` now returns an empty tuple instead of an empty string for
  predicates without arguments, and raises ``ValueError`` for malformed input.
* ``get_belief_value`` now preserves each argument as a single string and
  returns an empty tuple for a belief without arguments.
* ``askHow`` matches exact functor names; event requests also restrict the
  trigger, goal type and arity.

0.3.3 (2026-07-21)
------------------
* Updated to SPADE 4.1.4
* Updated and optimized dependencies
* Migration to UV
* Added CI pipelines for GH Actions

0.3.2 (2025-03-01)
------------------

* Updated to SPADE 4.0.1
* Updated dependencies
* License changed to MIT

0.3.1 (2024-01-06)
------------------

* Added new examples
* Added documentation
* Updated to SPADE 3.3.2

0.3.0 (2023-06-13)
------------------

* Updated to SPADE 3.3.0.

0.2.2 (2022-06-03)
------------------

* Added exception when belief is not initialized.
* Improved examples.
* Improved documentation.

0.2.1 (2020-04-13)
------------------

* Fixed a bug when updating beliefs.
* Upgraded spade version to 3.1.4.

0.2.0 (2020-02-24)
------------------

* Created add_custom_actions method.
* Added example for actions.
* Improved documentation.
* Added some helpers like pause_bdi, resume_bdi.
* Now the asl file in the constructor is mandatory.

0.1.4 (2019-07-10)
------------------

* Allow to send messages to JIDs stored as beliefs.

0.1.3 (2019-07-08)
------------------

* Allow .send to a list of receivers.
* Allow to receive messages with lists of lists.
* Fixed readme.

0.1.1 (2019-06-18)
------------------

* Moved from pyson to python-agentspeak
* Added some helpers like pause_bdi, resume_bdi.
* Now the asl file in the constructor is mandatory.
* Allow to send tell messages with no args.
* Allow sending messages with variables.
* Extended the examples.

0.1.0 (2019-03-09)
------------------

* First release on PyPI.
