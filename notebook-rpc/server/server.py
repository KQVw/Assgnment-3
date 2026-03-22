"""Application entry point for the notebook XML-RPC server."""

import argparse
from socketserver import ThreadingMixIn
from xmlrpc.server import SimpleXMLRPCRequestHandler, SimpleXMLRPCServer

from server.service import NotebookRpcService
from shared.contracts import (
    DEFAULT_HOST,
    DEFAULT_PORT,
    DEFAULT_RPC_PATH,
    build_server_url,
)


class RequestHandler(SimpleXMLRPCRequestHandler):
    rpc_paths = (DEFAULT_RPC_PATH,)


class ThreadedXmlRpcServer(ThreadingMixIn, SimpleXMLRPCServer):
    """SimpleXMLRPCServer variant that can handle multiple clients."""

    daemon_threads = True
    allow_reuse_address = True


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Start the notebook XML-RPC server.")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Host interface to bind.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Port to listen on.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    service = NotebookRpcService()

    with ThreadedXmlRpcServer(
        (args.host, args.port),
        requestHandler=RequestHandler,
        allow_none=True,
        logRequests=False,
    ) as server:
        server.register_introspection_functions()
        server.register_instance(service)

        print(f"Notebook XML-RPC server listening on {build_server_url(args.host, args.port)}")
        server.serve_forever()


if __name__ == "__main__":
    main()
