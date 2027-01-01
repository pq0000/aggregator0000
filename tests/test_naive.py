"""NaiveProxy admission: URI parsing, collection verifier, validator rules."""

from __future__ import annotations

import base64
import logging
import socket
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

if not logging.getLogger().handlers:
    logging.getLogger().addHandler(logging.NullHandler())
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "subscribe"))
sys.path.insert(0, str(ROOT / "tools"))

with patch.object(socket.socket, "connect", side_effect=AssertionError("offline test")):
    from airport import AirPort
    from outbound import verify
    from outbound.naive import parse_naive_uri

import validate_checked_output as validator

NAIVE_NODE = {
    "name": "naive-fixture",
    "type": "naive",
    "server": "fixture.invalid",
    "port": 443,
    "username": "user",
    "password": "pass",
    "protocol": "https",
}


class NaiveUriTests(unittest.TestCase):
    def test_https_and_quic_and_bare(self) -> None:
        node = parse_naive_uri("naive+https://user:pass@fixture.invalid:8443#My%20Node")
        self.assertEqual(node["protocol"], "https")
        self.assertEqual(node["port"], 8443)
        self.assertEqual(node["name"], "My Node")
        self.assertEqual(parse_naive_uri("naive+quic://u:p@fixture.invalid#n")["protocol"], "quic")
        bare = parse_naive_uri("naive://u:p@fixture.invalid")
        self.assertEqual(bare["protocol"], "https")
        self.assertEqual(bare["port"], 443)

    def test_rejects_incomplete(self) -> None:
        self.assertIsNone(parse_naive_uri("naive+https://fixture.invalid#n"))
        self.assertIsNone(parse_naive_uri("vless://u:p@fixture.invalid#n"))


class NaiveVerifyTests(unittest.TestCase):
    def test_collection_verifier(self) -> None:
        self.assertTrue(verify(dict(NAIVE_NODE)))
        self.assertTrue(verify({**NAIVE_NODE, "protocol": "quic"}))
        self.assertFalse(verify({**NAIVE_NODE, "protocol": "http"}))
        self.assertFalse(verify({**NAIVE_NODE, "username": ""}))
        self.assertFalse(verify({**NAIVE_NODE, "password": ""}))

    def test_decode_extracts_naive_lines(self) -> None:
        text = "naive+https://user:pass@fixture.invalid:443#only-naive"
        nodes = AirPort.decode(text=text, program="unused", special=True)
        self.assertEqual(len(nodes), 1)
        self.assertEqual(nodes[0]["type"], "naive")

    def test_decode_extracts_from_base64(self) -> None:
        text = base64.b64encode(b"naive+quic://user:pass@fixture.invalid:443#b64-naive").decode()
        nodes = AirPort.decode(text=text, program="unused", special=True)
        self.assertEqual(len(nodes), 1)
        self.assertEqual(nodes[0]["protocol"], "quic")


class NaiveValidatorTests(unittest.TestCase):
    def test_scope_and_rules(self) -> None:
        self.assertIn("naive", validator.SUPPORTED_PROTOCOLS)
        validator.validate_node(dict(NAIVE_NODE))
        validator.validate_node({**NAIVE_NODE, "protocol": "quic"})
        with self.assertRaises(validator.ValidationError):
            validator.validate_node({**NAIVE_NODE, "protocol": "http"})
        with self.assertRaises(validator.ValidationError):
            validator.validate_node({**NAIVE_NODE, "skip-cert-verify": True})
        with self.assertRaises(validator.ValidationError):
            validator.validate_node({**NAIVE_NODE, "username": ""})


if __name__ == "__main__":
    unittest.main()
