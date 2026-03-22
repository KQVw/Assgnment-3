"""Command-line entry point for the notebook XML-RPC client."""

from __future__ import annotations

import argparse
import socket

from client.interactive import run_interactive_session
from client.runtime import build_proxy, invoke_and_print
from shared.contracts import DEFAULT_CLIENT_TIMEOUT_SECONDS, DEFAULT_HOST, DEFAULT_PORT


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Notebook XML-RPC client.")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Server host.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Server port.")
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_CLIENT_TIMEOUT_SECONDS,
        help="Socket timeout in seconds.",
    )

    subparsers = parser.add_subparsers(dest="command")
    parser.set_defaults(command="interactive")

    subparsers.add_parser("interactive", help="Start the interactive menu-driven client.")
    subparsers.add_parser("health-check", help="Call health_check() on the server.")

    ping_parser = subparsers.add_parser("ping", help="Call ping(message) on the server.")
    ping_parser.add_argument("--message", required=True, help="Message to send to the server.")

    add_note_parser = subparsers.add_parser("add-note", help="Store a note for a topic.")
    add_note_parser.add_argument("--topic", required=True, help="Topic name.")
    add_note_parser.add_argument("--text", required=True, help="Note text.")
    add_note_parser.add_argument("--timestamp", required=True, help="Note timestamp.")

    get_topic_parser = subparsers.add_parser("get-topic", help="Fetch notes for a topic.")
    get_topic_parser.add_argument("--topic", required=True, help="Topic name.")

    wiki_parser = subparsers.add_parser(
        "append-wikipedia",
        help="Search Wikipedia on the server and append the best result to an existing topic.",
    )
    wiki_parser.add_argument("--topic", required=True, help="Existing topic name.")
    wiki_parser.add_argument("--search-term", required=True, help="Wikipedia search term.")

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    socket.setdefaulttimeout(args.timeout)
    proxy = build_proxy(args.host, args.port)

    if args.command == "interactive":
        return run_interactive_session(proxy)

    return invoke_and_print(proxy, args)


if __name__ == "__main__":
    raise SystemExit(main())
