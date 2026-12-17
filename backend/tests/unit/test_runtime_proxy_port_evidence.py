"""§3.10.15: consistency of synthetic port evidence confers no access."""
import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import FrozenInstanceError, fields, replace
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

from test_runtime_adapter import BOX, B

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2] / "src"), *sys.path]):
    from cyberlab.sandbox_manager import proxy_port_evidence as pp

PUBLIC = pp.DeclaredPort("entry", 1, "tcp", True)
PRIVATE = pp.DeclaredPort("internal", 65535, "tcp", False)
ORIGIN = pp.ProxyOrigin(B, BOX, "web_attack", 2, (PUBLIC, PRIVATE))
TARGET = pp.ProxyTarget(replace(B), BOX, 1)


class ProxyPortTests(unittest.TestCase):
    def reject(self, origin=ORIGIN, candidate=TARGET):
        self.assertIs(pp.check_proxy_port(origin, candidate), pp.ProxyCheck.REJECTED)

    def test_consistency_is_only_pending(self):
        self.assertEqual({item.name: item.value for item in pp.ProxyCheck},
                         {"PENDING": "pending", "REJECTED": "rejected"})
        for ports, port in (
            (ORIGIN.ports, 1),
            ((PUBLIC,), 1),
            ((replace(PUBLIC, proxy=False), replace(PRIVATE, proxy=True)), 65535),
        ):
            pair = (replace(ORIGIN, ports=ports, declared_count=len(ports)), replace(TARGET, port=port))
            before = deepcopy(pair)
            self.assertIs(pp.check_proxy_port(*pair), pp.ProxyCheck.PENDING)
            self.assertEqual(pair, before)

    def test_frozen_and_redacted(self):
        for value, marker in ((ORIGIN, BOX), (TARGET, BOX), (PRIVATE, PRIVATE.name)):
            self.assertFalse(hasattr(value, "__dict__"))
            self.assertNotIn(marker, repr(value))
            with self.assertRaises(FrozenInstanceError):
                setattr(value, fields(value)[0].name, None)

    def test_unknown_or_inapplicable_source(self):
        for value in (None, {}, (), object()):
            self.reject(value)
            self.reject(candidate=value)
        for kind in ("log_analysis", "range", None):
            self.reject(replace(ORIGIN, kind=kind))
        for binding in (replace(B, sandbox_kind="code_exec"), replace(B, generation=UUID(int=0)),
                        replace(B, scenario_version=True), None):
            self.reject(replace(ORIGIN, binding=binding), replace(TARGET, binding=binding))

    def test_each_binding_field_must_match(self):
        changes = {"scenario_version": 2, "generation": uuid4(), "sandbox_kind": "code_exec"}
        for field in fields(B):
            name = field.name
            other = changes[name] if name in changes else getattr(B, name)[:-1] + "A"
            self.reject(candidate=replace(TARGET, binding=replace(B, **{name: other})))

    def test_exact_container_only(self):
        for changed in (BOX.upper(), BOX[:-1], BOX + "-other"):
            self.reject(candidate=replace(TARGET, container_id=changed))
        for bad in ("", "a b", "a\n", "\u200b", None):
            self.reject(replace(ORIGIN, container_id=bad), replace(TARGET, container_id=bad))

    def test_projection_count_and_completeness(self):
        for count in (0, -1, 1, 3, 2.0):
            self.reject(replace(ORIGIN, declared_count=count))
        self.reject(replace(ORIGIN, ports=(PUBLIC,), declared_count=True))
        self.reject(replace(ORIGIN, ports=(), declared_count=0))
        self.reject(replace(ORIGIN, ports=(PUBLIC,)))
        self.reject(replace(ORIGIN, ports=list(ORIGIN.ports)))

    def test_no_selection_from_ambiguous_or_nonproxy_entries(self):
        for extra in (PUBLIC, replace(PRIVATE, name=PUBLIC.name), replace(PRIVATE, container_port=1),
                      replace(PRIVATE, proxy=True)):
            self.reject(replace(ORIGIN, ports=(PUBLIC, extra)))
        self.reject(replace(ORIGIN, ports=(replace(PUBLIC, proxy=False), PRIVATE)))
        for bad in (0, 2, 65535, 65536, True, 1.0, "1"):
            self.reject(candidate=replace(TARGET, port=bad))

    def test_malformed_nonproxy_entry_also_rejects(self):
        for bad in (None, {}, replace(PRIVATE, name=42), replace(PRIVATE, protocol="udp"),
                    replace(PRIVATE, proxy=0), replace(PRIVATE, container_port=True),
                    replace(PRIVATE, container_port=0), replace(PRIVATE, container_port=65536)):
            self.reject(replace(ORIGIN, ports=(PUBLIC, bad)))

    def test_no_comparison_hash_or_iteration_of_lookalikes(self):
        calls = []

        def touch(*args):
            calls.append(True)
            raise RuntimeError

        class Text(str):
            __eq__ = __ne__ = __hash__ = __getattribute__ = touch

        class Number(int):
            __eq__ = __ne__ = __hash__ = __le__ = __ge__ = touch

        class Rows(tuple):
            __len__ = __iter__ = touch

        class Extra(pp.ProxyTarget):
            __slots__ = ("extra",)

        class ExtraPort(pp.DeclaredPort):
            __slots__ = ("extra",)

        class ExtraOrigin(pp.ProxyOrigin):
            __slots__ = ("extra",)

        self.reject(ExtraOrigin(B, BOX, "web_attack", 2, ORIGIN.ports))
        self.reject(replace(ORIGIN, ports=(PUBLIC, ExtraPort("internal", 65535, "tcp", False))))
        self.reject(candidate=Extra(B, BOX, 1))
        self.reject(candidate=replace(TARGET, container_id=Text(BOX)))
        self.reject(candidate=replace(TARGET, port=Number(1)))
        self.reject(replace(ORIGIN, kind=Text("web_attack")))
        self.reject(replace(ORIGIN, ports=Rows(ORIGIN.ports)))
        self.reject(replace(ORIGIN, declared_count=Number(2)))
        self.reject(replace(ORIGIN, binding=replace(B, scenario_version=Number(1))))
        for bad in (replace(PRIVATE, name=Text("internal")), replace(PRIVATE, protocol=Text("tcp")),
                    replace(PRIVATE, container_port=Number(65535))):
            self.reject(replace(ORIGIN, ports=(PUBLIC, bad)))
        self.assertEqual(calls, [])

    def test_ordinary_exception_is_private(self):
        output = io.StringIO()
        with (
            redirect_stdout(output), redirect_stderr(output), self.assertNoLogs(),
            patch.object(pp, "_valid", side_effect=RuntimeError(BOX)) as check,
        ):
            self.reject()
            check.assert_called_once()
        self.assertEqual(output.getvalue(), "")
