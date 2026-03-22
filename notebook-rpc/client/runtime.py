"""Reusable client-side helpers for RPC calls and error handling."""

from __future__ import annotations

import argparse
import json
import socket
import sys
import xmlrpc.client
from typing import Callable

from shared.contracts import (
    DEFAULT_HOST,
    DEFAULT_PORT,
    EXTERNAL_SERVICE_FAULT_CODE,
    STORAGE_FAULT_CODE,
    VALIDATION_FAULT_CODE,
    build_server_url,
)

OutputFn = Callable[[str], None]
ErrorFn = Callable[[str], None]


def build_proxy(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> xmlrpc.client.ServerProxy:
    return xmlrpc.client.ServerProxy(build_server_url(host, port), allow_none=True)


def execute_command(proxy: xmlrpc.client.ServerProxy, args: argparse.Namespace) -> dict[str, object]:
    if args.command == "health-check":
        return proxy.health_check()
    if args.command == "ping":
        return proxy.ping(args.message)
    if args.command == "add-note":
        return proxy.add_note(args.topic, args.text, args.timestamp)
    if args.command == "get-topic":
        return proxy.get_notes_by_topic(args.topic)
    if args.command == "append-wikipedia":
        return proxy.append_wikipedia_info(args.topic, args.search_term)
    raise ValueError(f"Unsupported command: {args.command}")


def format_fault_message(fault: xmlrpc.client.Fault) -> str:
    if fault.faultCode == VALIDATION_FAULT_CODE:
        return f"Validation error [{fault.faultCode}]: {fault.faultString}"
    if fault.faultCode == STORAGE_FAULT_CODE:
        return f"Storage error [{fault.faultCode}]: {fault.faultString}"
    if fault.faultCode == EXTERNAL_SERVICE_FAULT_CODE:
        return f"External service error [{fault.faultCode}]: {fault.faultString}"
    return f"Server returned RPC fault [{fault.faultCode}]: {fault.faultString}"


def print_json_response(response: dict[str, object], output_fn: OutputFn = print) -> None:
    output_fn(json.dumps(response, indent=2))


def invoke_and_print(
    proxy: xmlrpc.client.ServerProxy,
    args: argparse.Namespace,
    output_fn: OutputFn = print,
    error_fn: ErrorFn | None = None,
) -> int:
    if error_fn is None:
        error_fn = lambda message: print(message, file=sys.stderr)

    try:
        response = execute_command(proxy, args)
    except (ConnectionRefusedError, socket.timeout, OSError) as exc:
        error_fn(f"Could not reach server: {exc}")
        return 1
    except xmlrpc.client.Fault as exc:
        error_fn(format_fault_message(exc))
        return 1
    except xmlrpc.client.ProtocolError as exc:
        error_fn(f"Protocol error while talking to server: {exc.errcode} {exc.errmsg}")
        return 1

    print_json_response(response, output_fn=output_fn)
    return 0
