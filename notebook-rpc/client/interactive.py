"""Interactive menu-driven client for the notebook XML-RPC server."""

from __future__ import annotations

from argparse import Namespace
from datetime import datetime, timezone
from typing import Callable
import xmlrpc.client

from client.runtime import invoke_and_print

InputFn = Callable[[str], str]
OutputFn = Callable[[str], None]
ErrorFn = Callable[[str], None]

MENU_TEXT = """
Notebook RPC Menu
1. Health check
2. Add note
3. Get topic
4. Append Wikipedia info
5. Ping
0. Exit
""".strip()


def run_interactive_session(
    proxy: xmlrpc.client.ServerProxy,
    input_fn: InputFn = input,
    output_fn: OutputFn = print,
    error_fn: ErrorFn = print,
) -> int:
    while True:
        output_fn(MENU_TEXT)
        choice = input_fn("Select an option: ").strip()

        if choice == "0":
            output_fn("Exiting interactive client.")
            return 0

        args = _build_args_for_choice(choice, input_fn=input_fn, output_fn=output_fn, error_fn=error_fn)
        if args is None:
            continue

        invoke_and_print(proxy, args, output_fn=output_fn, error_fn=error_fn)
        output_fn("")


def _build_args_for_choice(
    choice: str,
    input_fn: InputFn,
    output_fn: OutputFn,
    error_fn: ErrorFn,
) -> Namespace | None:
    if choice == "1":
        return Namespace(command="health-check")
    if choice == "2":
        topic = _prompt_non_empty(input_fn, error_fn, "Topic: ")
        text = _prompt_non_empty(input_fn, error_fn, "Text: ")
        timestamp = _prompt_timestamp(input_fn, output_fn)
        return Namespace(command="add-note", topic=topic, text=text, timestamp=timestamp)
    if choice == "3":
        topic = _prompt_non_empty(input_fn, error_fn, "Topic: ")
        return Namespace(command="get-topic", topic=topic)
    if choice == "4":
        topic = _prompt_non_empty(input_fn, error_fn, "Existing topic: ")
        search_term = _prompt_non_empty(input_fn, error_fn, "Wikipedia search term: ")
        return Namespace(command="append-wikipedia", topic=topic, search_term=search_term)
    if choice == "5":
        message = _prompt_non_empty(input_fn, error_fn, "Ping message: ")
        return Namespace(command="ping", message=message)

    error_fn(f"Unknown option: {choice}")
    return None


def _prompt_non_empty(input_fn: InputFn, error_fn: ErrorFn, prompt: str) -> str:
    while True:
        value = input_fn(prompt).strip()
        if value:
            return value
        error_fn("Input must not be empty.")


def _prompt_timestamp(input_fn: InputFn, output_fn: OutputFn) -> str:
    value = input_fn("Timestamp (press Enter to use current UTC time): ").strip()
    if value:
        return value

    generated_timestamp = datetime.now(timezone.utc).isoformat()
    output_fn(f"Using current UTC timestamp: {generated_timestamp}")
    return generated_timestamp
