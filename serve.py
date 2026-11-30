"""Serve the local EnergyPlus workbench; original Poisson app remains at /legacy/."""

import argparse
from pathlib import Path
from thermal.server import Server
from thermal.service import Service


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8920)
    parser.add_argument("--state", type=Path, default=Path(".runtime/review"))
    args = parser.parse_args()
    service = Service(args.state)
    server = Server(("127.0.0.1", args.port), service)
    print(f"Thermal Commons: http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        service.close()


if __name__ == "__main__":
    main()
