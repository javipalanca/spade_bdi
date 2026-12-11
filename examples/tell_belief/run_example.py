import argparse
import asyncio
import getpass
import spade

from spade_bdi.bdi import BDIAgent


async def main(server, password):
    b = BDIAgent("slave_1@{}".format(server), password, "slave.asl")
    b.bdi.set_belief("master", "master@{}".format(server))

    a = BDIAgent("master@{}".format(server), password, "master.asl")
    a.bdi.set_belief("slave1", "slave_1@{}".format(server))

    # the agents begin together, once all of them have started: no message is
    # sent to an agent that does not exist yet
    await spade.start_agents([b, a], barrier=True)

    await asyncio.sleep(2)
    await a.stop()
    await b.stop()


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
