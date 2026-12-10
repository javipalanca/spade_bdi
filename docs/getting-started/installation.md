# Installation

SPADE-BDI supports Python 3.11 through 3.14. Install it with pip:

```bash
pip install spade_bdi
```

Or add it to a project managed with [uv](https://docs.astral.sh/uv/):

```bash
uv add spade_bdi
```

This installs [SPADE](https://spadeagents.eu/docs/spade/) too, with its built-in XMPP server: you don't need anything
else to run your agents. SPADE-BDI also works with any other XMPP server (see
[the XMPP server](https://spadeagents.eu/docs/spade/getting-started/xmpp-server/) in the SPADE docs).

!!! note "The BDI inspector"
    The [BDI inspector](../guides/inspector.md) of the web interface needs SPADE 4.3 or later. With an older SPADE,
    BDI agents work as always, without the inspector.

## From the sources

The sources of SPADE-BDI are on [GitHub](https://github.com/javipalanca/spade_bdi). Clone the repository:

```bash
git clone https://github.com/javipalanca/spade_bdi.git
cd spade_bdi
```

And install it:

```bash
pip install .
```

To work on SPADE-BDI itself, see [Contributing](../about/contributing.md).
