"""
The BDI inspector of the web interface: a trader that buys while the price (a
percept) is low, and a bank. Open http://localhost:10000/spade/ext/bdi/ (the trader)
and http://localhost:10001/spade/ext/bdi/ (the bank).

    python run_example.py              # with the XMPP server of SPADE
    python run_example.py --no-embedded --server localhost --password secret
"""

import argparse
import asyncio
import random
from pathlib import Path

import spade
from spade.behaviour import PeriodicBehaviour
from spade.template import Template

from spade_bdi.bdi import BDIAgent

HERE = Path(__file__).resolve().parent


class Trader(BDIAgent):
    class Market(PeriodicBehaviour):
        """The market: a new price every few seconds, and sometimes a salary (percepts)."""

        async def run(self):
            self.agent.bdi.set_belief("price", random.randint(5, 30), replace=True)
            if random.random() < 0.25:
                self.agent.bdi.set_belief("salary", random.randint(30, 60), replace=True)

    async def setup(self):
        # with a template, so that it does not receive (and keep) the BDI messages
        self.add_behaviour(self.Market(period=3), Template(metadata={"market": "1"}))


async def main(server, password, port):
    bank = BDIAgent(f"bank@{server}", password, str(HERE / "bank.asl"))
    trader = Trader(f"trader@{server}", password, str(HERE / "trader.asl"))
    trader.bdi.set_belief("bank", f"bank@{server}")
    # they begin together: the trader does not pay a bank that does not exist yet
    await spade.start_agents([bank, trader], barrier=True)
    bank.web.start(hostname="localhost", port=port + 1)
    trader.web.start(hostname="localhost", port=port)

    print(f"Trader: http://localhost:{port}/spade/ext/bdi/")
    print(f"Bank:   http://localhost:{port + 1}/spade/ext/bdi/")
    print("Press Ctrl+C to stop")
    try:
        while trader.is_alive():
            await asyncio.sleep(1)
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    await trader.stop()
    await bank.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--server", default="localhost", help="XMPP server")
    parser.add_argument("--password", default="secret", help="password of the agents")
    parser.add_argument(
        "--port", type=int, default=10000, help="web port of the trader"
    )
    parser.add_argument(
        "--no-embedded",
        dest="embedded",
        action="store_false",
        help="use your own XMPP server instead of the one of SPADE",
    )
    args = parser.parse_args()
    spade.run(
        main(args.server, args.password, args.port), embedded_xmpp_server=args.embedded
    )
