import argparse
import asyncio
import getpass

import spade

from spade_bdi.bdi import BDIAgent


async def main(server, password):
    b = BDIAgent("receiver@{}".format(server), password, "receiver.asl")
    b.bdi.set_belief("sender", "sender@{}".format(server))

    a = BDIAgent("sender@{}".format(server), password, "sender.asl")
    a.bdi.set_belief("receiver", "receiver@{}".format(server))

    # the agents begin together, once all of them have started: no message is
    # sent to an agent that does not exist yet
    await spade.start_agents([b, a], barrier=True)

    await asyncio.sleep(5)

    await b.stop()
    await a.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--server", help="XMPP Server")
    parser.add_argument("--password", help="Password")
    args = parser.parse_args()

    if args.server is None:
        server = input("XMPP Server> ")
    else:
        server = args.server

    if args.password is None:
        passwd = getpass.getpass()
    else:
        passwd = args.password
    spade.run(main(server, passwd))
