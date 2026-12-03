"""Start the web server: python -m faraway.web [--host 0.0.0.0] [--port 8095]"""

import argparse

import uvicorn

from faraway.bots.registry import ready_bots

parser = argparse.ArgumentParser(prog="faraway.web")
parser.add_argument("--host", default="127.0.0.1")
parser.add_argument("--port", type=int, default=8095)
parser.add_argument("--reload", action="store_true", help="restart on code changes (development)")
args = parser.parse_args()

ready_bots()  # test all bots now (takes a moment), not when the first room is opened
uvicorn.run("faraway.web.app:app", host=args.host, port=args.port, reload=args.reload, proxy_headers=True)
