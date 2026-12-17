"""§2.7.1: structural checks only, using inert declarations."""

import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2] / "src"), *sys.path]):
    from cyberlab.domain import scenario_runtime as sr

valid = sr.is_valid_scenario_runtime


class ScenarioRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.health = {"type": "tcp", "port": 1, "timeout_seconds": 1}
        self.port = {"name": "sample", "container_port": 65535, "protocol": "tcp", "proxy": False}
        self.file = {"flag_id": "sample", "path": "opaque", "owner": "root", "group": "root", "mode": "0400"}
        self.runtime = {
            "healthcheck": self.health, "ports": [self.port], "flag_files": [self.file],
            "entrypoint_user": "entry", "runtime_user": "app", "player_user": "player",
        }
        self.web = {"kind": "web_attack", "runtime": self.runtime}
        self.layers = (self.web, self.runtime, self.health, self.port, self.file)

    def reject_field(self, layer, key, *values):
        for value in values:
            with self.subTest(key=key), patch.dict(layer, {key: value}):
                self.assertIs(valid(self.web), False)

    def test_minimal_and_optional_fields_unchanged(self):
        self.assertIs(valid({"kind": "log_analysis"}), True)
        original = deepcopy(self.web)
        self.assertIs(valid(self.web), True)
        self.assertEqual(self.web, original)
        self.health.update(type="http", port=65535, interval_seconds=1, path="/", expect_status=200)
        self.runtime.update(app_base="opaque", read_only_root=False, flag_files=[])
        self.runtime["ports"].append(dict(self.port, container_port=1, proxy=True))
        before = deepcopy(self.web)
        self.assertIs(valid(self.web), True)
        self.assertEqual(self.web, before)

    def test_projection_and_kind(self):
        for bad in (None, [], {}, {"kind": "web_attack"}, {"kind": "log_analysis", "runtime": None},
                    dict(self.web, kind="log_analysis"), dict(self.web, kind="WEB_ATTACK"),
                    dict(self.web, scenario={"kind": "web_attack"}), dict(self.web, randomization={})):
            self.assertIs(valid(bad), False)

    def test_every_required_field_and_no_extensions(self):
        for layer in self.layers:
            for key in tuple(layer):
                with self.subTest(missing=key), patch.dict(layer):
                    del layer[key]
                    self.assertIs(valid(self.web), False)
                self.reject_field(layer, key, None)
            self.reject_field(layer, "unknown", True)

    def test_optional_does_not_accept_null_or_coercion(self):
        self.reject_field(self.runtime, "app_base", None, 1)
        self.reject_field(self.runtime, "read_only_root", None, 1, "true")
        self.reject_field(self.health, "path", None, b"/")
        self.reject_field(self.health, "expect_status", None, True, 200.0, "200")
        self.reject_field(self.health, "interval_seconds", None, 0, -1, True)

    def test_ports_health_and_arrays(self):
        for layer, key in ((self.health, "port"), (self.port, "container_port")):
            self.reject_field(layer, key, 0, 65536, True, "80", 80.0)
        self.reject_field(self.health, "type", "https")
        self.reject_field(self.health, "timeout_seconds", 0, -1, True)
        self.reject_field(self.port, "protocol", "udp")
        self.reject_field(self.port, "proxy", 0, "false")
        self.reject_field(self.runtime, "ports", [], (self.port,), [self.port, None])
        self.reject_field(self.runtime, "flag_files", (), [self.file, {}])
        self.reject_field(self.runtime, "runtime_user", 1, False)

    def test_fixed_file_metadata(self):
        for field in ("owner", "group"):
            self.reject_field(self.file, field, "user", 0)
        self.reject_field(self.file, "mode", "400", "0600", 400)
        self.reject_field(self.file, "path", True)
        self.reject_field(self.file, "value", "synthetic")

    def test_nested_cycles(self):
        recursive = {}
        recursive["runtime"] = recursive
        self.assertIs(valid(recursive), False)
        items = []
        items.append(items)
        self.reject_field(self.runtime, "ports", items)

    def test_no_untrusted_comparison_or_traversal(self):
        calls = []

        def touch(*args):
            calls.append(True)
            raise RuntimeError

        class HostileType(type):
            __eq__ = __hash__ = touch

        class Hostile(metaclass=HostileType):
            __eq__ = __getattribute__ = touch

        class Text(str):
            __eq__ = __ne__ = __getattribute__ = __repr__ = touch
            __hash__ = str.__hash__

        class Number(int):
            __eq__ = __lt__ = __int__ = touch

        class Array(list):
            __iter__ = __len__ = touch

        class Mapping(dict):
            items = __iter__ = __len__ = touch

        self.assertIs(valid(Hostile()), False)
        self.assertIs(valid({Text("kind"): "log_analysis"}), False)
        self.reject_field(self.runtime, "app_base", Hostile())
        self.assertIs(valid(Mapping(self.web)), False)
        self.reject_field(self.web, "kind", Text("web_attack"))
        self.reject_field(self.runtime, "ports", Array([self.port]))
        self.reject_field(self.health, "port", Number(1))
        self.reject_field(self.runtime, "flag_files", [Mapping(self.file)])
        self.assertEqual(calls, [])

    def test_rejections_do_not_emit_input_or_errors(self):
        output = io.StringIO()
        marker = "synthetic-private"
        wrapped = "prefix-flag" + "{" + marker + "}-suffix"
        with redirect_stdout(output), redirect_stderr(output), self.assertNoLogs():
            for layer, key in ((self.runtime, "app_base"), (self.port, "name"),
                               (self.health, "path"), (self.file, "flag_id")):
                self.reject_field(layer, key, wrapped)
            self.reject_field(self.health, "port", marker)
            with patch.object(sr._Declaration, "model_validate", side_effect=RuntimeError(marker)) as check:
                self.assertIs(valid(self.web), False)
                check.assert_called_once()
        self.assertEqual(output.getvalue(), "")
