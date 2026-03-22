"""Tests for command-line and interactive client helpers."""

from __future__ import annotations

import unittest

from client.client import parse_args
from client.interactive import run_interactive_session


class FakeProxy:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def health_check(self) -> dict[str, object]:
        self.calls.append(("health_check", ()))
        return {"status": "ok"}

    def ping(self, message: str) -> dict[str, object]:
        self.calls.append(("ping", (message,)))
        return {"status": "ok", "echoed_message": message}

    def add_note(self, topic: str, text: str, timestamp: str) -> dict[str, object]:
        self.calls.append(("add_note", (topic, text, timestamp)))
        return {"status": "ok", "topic": topic, "text": text, "timestamp": timestamp}

    def get_notes_by_topic(self, topic: str) -> dict[str, object]:
        self.calls.append(("get_notes_by_topic", (topic,)))
        return {"status": "ok", "topic": topic, "found": True, "note_count": 0, "notes": []}

    def append_wikipedia_info(self, topic: str, search_term: str) -> dict[str, object]:
        self.calls.append(("append_wikipedia_info", (topic, search_term)))
        return {"status": "ok", "topic": topic, "search_term": search_term, "found": True}


class ClientParseArgsTests(unittest.TestCase):
    def test_parse_args_defaults_to_interactive_mode(self) -> None:
        args = parse_args([])

        self.assertEqual(args.command, "interactive")

    def test_parse_args_supports_append_wikipedia_command(self) -> None:
        args = parse_args([
            "append-wikipedia",
            "--topic",
            "Distributed Systems",
            "--search-term",
            "rpc",
        ])

        self.assertEqual(args.command, "append-wikipedia")
        self.assertEqual(args.topic, "Distributed Systems")
        self.assertEqual(args.search_term, "rpc")


class InteractiveClientTests(unittest.TestCase):
    def test_interactive_session_can_add_note_then_exit(self) -> None:
        proxy = FakeProxy()
        inputs = iter([
            "2",
            "Distributed Systems",
            "RPC basics",
            "2025-03-22T09:00:00",
            "0",
        ])
        outputs: list[str] = []
        errors: list[str] = []

        exit_code = run_interactive_session(
            proxy,
            input_fn=lambda prompt: next(inputs),
            output_fn=outputs.append,
            error_fn=errors.append,
        )

        self.assertEqual(exit_code, 0)
        self.assertEqual(errors, [])
        self.assertEqual(
            proxy.calls,
            [("add_note", ("Distributed Systems", "RPC basics", "2025-03-22T09:00:00"))],
        )
        self.assertTrue(any('"status": "ok"' in message for message in outputs))

    def test_interactive_session_can_generate_default_timestamp(self) -> None:
        proxy = FakeProxy()
        inputs = iter([
            "2",
            "Distributed Systems",
            "RPC basics",
            "",
            "0",
        ])
        outputs: list[str] = []
        errors: list[str] = []

        run_interactive_session(
            proxy,
            input_fn=lambda prompt: next(inputs),
            output_fn=outputs.append,
            error_fn=errors.append,
        )

        self.assertEqual(len(proxy.calls), 1)
        method_name, args = proxy.calls[0]
        self.assertEqual(method_name, "add_note")
        self.assertEqual(args[0], "Distributed Systems")
        self.assertEqual(args[1], "RPC basics")
        self.assertTrue(str(args[2]))
        self.assertTrue(any(message.startswith("Using current UTC timestamp:") for message in outputs))

    def test_interactive_session_reports_unknown_option(self) -> None:
        proxy = FakeProxy()
        inputs = iter(["9", "0"])
        outputs: list[str] = []
        errors: list[str] = []

        run_interactive_session(
            proxy,
            input_fn=lambda prompt: next(inputs),
            output_fn=outputs.append,
            error_fn=errors.append,
        )

        self.assertEqual(proxy.calls, [])
        self.assertIn("Unknown option: 9", errors)


if __name__ == "__main__":
    unittest.main()
