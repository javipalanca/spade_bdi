# Examples

The [`examples/`](https://github.com/javipalanca/spade_bdi/tree/master/examples) folder of the repository has complete
programs: each one is a `run_example.py` with the AgentSpeak programs of its agents.

## Running the examples

The examples need an XMPP server. Run the one of SPADE in a terminal:

```bash
spade run
```

And run an example from its folder (its programs are read from there), with any password, as the agents are
registered automatically:

```bash
cd examples/basic
python run_example.py --server localhost --password secret
```

`examples/run_all.py` runs them all, one after the other.

## The examples

| Example | What it shows |
| --- | --- |
| [`basic`](https://github.com/javipalanca/spade_bdi/tree/master/examples/basic) | Set, read and remove beliefs from Python. |
| [`actions`](https://github.com/javipalanca/spade_bdi/tree/master/examples/actions) | [Custom actions and functions](guides/custom-actions.md). |
| [`counter`](https://github.com/javipalanca/spade_bdi/tree/master/examples/counter) | A loop that changes a belief, and plans chosen by their context. |
| [`sender_receiver`](https://github.com/javipalanca/spade_bdi/tree/master/examples/sender_receiver) | Two agents that exchange messages. |
| [`master_slave`](https://github.com/javipalanca/spade_bdi/tree/master/examples/master_slave) | A master that tells beliefs to two slaves. |
| [`tell_belief`](https://github.com/javipalanca/spade_bdi/tree/master/examples/tell_belief) | `tell` a belief and `achieve` a goal. |
| [`untell`](https://github.com/javipalanca/spade_bdi/tree/master/examples/untell) | `untell` a belief. |
| [`send_achieve`](https://github.com/javipalanca/spade_bdi/tree/master/examples/send_achieve) | Ask another agent to `achieve` goals. |
| [`send_achieve_param`](https://github.com/javipalanca/spade_bdi/tree/master/examples/send_achieve_param) | `achieve` goals with arguments. |
| [`unachieve_no_recursive`](https://github.com/javipalanca/spade_bdi/tree/master/examples/unachieve_no_recursive) | `unachieve` a goal. |
| [`unachieve_while`](https://github.com/javipalanca/spade_bdi/tree/master/examples/unachieve_while) | `unachieve` a goal that repeats itself. |
| [`tell_how`](https://github.com/javipalanca/spade_bdi/tree/master/examples/tell_how) | Send plans with `tellHow`. |
| [`untell_how`](https://github.com/javipalanca/spade_bdi/tree/master/examples/untell_how) | Remove plans with `untellHow`. |
| [`ask_how`](https://github.com/javipalanca/spade_bdi/tree/master/examples/ask_how) | Ask another agent for its plans with `askHow`. |
| [`web_inspector`](https://github.com/javipalanca/spade_bdi/tree/master/examples/web_inspector) | The [BDI inspector](guides/inspector.md): a trader and a bank. It runs the XMPP server of SPADE itself. |
| [`predict_3d_params`](https://github.com/javipalanca/spade_bdi/tree/master/examples/predict_3d_params) | A BDI coordinator that orchestrates Python agents to choose the parameters of a 3D printer. |
