# Custom actions and functions

Extend AgentSpeak with your own actions and functions, written in Python. Override the `add_custom_actions` method of
your agent and decorate them with `actions.add_function` (functions) or `actions.add` (actions):

```python
import agentspeak
from spade_bdi.bdi import BDIAgent


class MyCustomBDIAgent(BDIAgent):
    def add_custom_actions(self, actions):
        @actions.add_function(".my_function", (int,))
        def _my_function(x):
            return x * x

        @actions.add(".my_action", 1)
        def _my_action(agent, term, intention):
            arg = agentspeak.grounded(term.args[0], intention.scope)
            print(arg)
            yield
```

And use them in the program of the agent:

```text
!start.

+!start <-
    .my_function(4, R);
    .my_action(R).
```

## Functions

`actions.add_function(name, types)` takes the name of the function (starting with a dot) and a tuple with the types of
its parameters, such as `(int, str)`. The function receives the values of the arguments and returns its result. In
AgentSpeak the function has one more argument, which is unified with the result: `.my_function(4, R)` binds `R` to
`16`.

## Actions

`actions.add(name, arity)` takes the name of the action (starting with a dot) and its number of parameters. The action
is a generator that receives three parameters:

- `agent`: the AgentSpeak agent.
- `term`: the term of the action. `term.args` are its arguments, which may have variables:
  `agentspeak.grounded(term.args[0], intention.scope)` gets the value of the first one.
- `intention`: the intention that runs the action, with its variables in `intention.scope`.

The action yields once when it succeeds. If it ends without yielding, the action fails, and so does the plan.

## Using the agent from an action

Your actions are defined inside a method of your agent, so they can use it, for example to send a message or to read
its beliefs from Python:

```python
class Thermostat(BDIAgent):
    def add_custom_actions(self, actions):
        @actions.add_function(".temperature", ())
        def _temperature():
            return self.sensor.read()
```

The `examples/actions` folder of the repository has a complete example.
