"""§3.10.17: compare synthetic registration, snapshot and candidate without provisioning."""
import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import FrozenInstanceError, fields, replace
from decimal import Decimal, localcontext
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

from test_runtime_adapter import B

with patch.object(sys, "path", [str(Path(__file__).parents[2] / "src"), *sys.path]):
    from cyberlab.sandbox_manager import provision_limits as pl

IMAGE = "synthetic-private-id"
REG = pl.ImageRegistration(B, "web_attack", IMAGE)
PLAN = pl.ProvisionLimits(replace(B), IMAGE, 1, 512, 256)
CANDIDATE = deepcopy(PLAN)


class ProvisionLimitsTests(unittest.TestCase):
    def reject(self, registration=REG, snapshot=PLAN, candidate=CANDIDATE):
        self.assertIs(pl.check_provision_limits(registration, snapshot, candidate), pl.ProvisionLimitsCheck.REJECTED)

    def test_consistency_only_pending_at_exact_limits(self):
        self.assertEqual({item.name: item.value for item in pl.ProvisionLimitsCheck},
                         {"REJECTED": "rejected", "PENDING": "pending"})
        for cpu, equivalent, memory, pids in (
            (Decimal("0.1"), Decimal("0.100"), 64, 16),
            (Decimal("16.0"), 16, 65536, 4096),
            (1, Decimal("1.000"), 512, 256),
        ):
            snapshot = replace(PLAN, cpu_cores=cpu, memory_mb=memory, pids_limit=pids)
            args = REG, snapshot, replace(snapshot, cpu_cores=equivalent)
            before = deepcopy(args)
            self.assertIs(pl.check_provision_limits(*args), pl.ProvisionLimitsCheck.PENDING)
            self.assertEqual(args, before)

    def test_closed_inputs_and_immutable_values(self):
        for bad in (None, {}, (), object()):
            self.reject(registration=bad)
            self.reject(snapshot=bad)
            self.reject(candidate=bad)
        for obj in (REG, PLAN):
            self.assertFalse(hasattr(obj, "__dict__"))
            self.assertNotIn(IMAGE, repr(obj))
            with self.assertRaises(FrozenInstanceError):
                obj.image_ref = "other"
        self.reject(registration=replace(REG, kind="log_analysis"))

    def test_same_image_never_excuses_different_binding(self):
        changes = {"scenario_version": 2, "generation": uuid4(), "sandbox_kind": "code_exec"}
        for field in fields(B):
            name = field.name
            other = changes[name] if name in changes else getattr(B, name)[:-1] + "A"
            drift = replace(PLAN, binding=replace(B, **{name: other}))
            self.reject(snapshot=drift, candidate=drift)
            self.reject(candidate=drift)
        for bad in (replace(B, generation=UUID(int=0)), replace(B, sandbox_kind="code_exec"),
                    replace(B, scenario_version=True)):
            same = replace(PLAN, binding=bad)
            self.reject(replace(REG, binding=bad), same, same)

    def test_image_requires_exact_approved_value(self):
        for changed in (IMAGE.upper(), IMAGE[:-1], IMAGE + "-other"):
            drift = replace(PLAN, image_ref=changed)
            self.reject(snapshot=drift, candidate=drift)
            self.reject(snapshot=drift)
            self.reject(candidate=drift)
        for bad in ("", "a b", "a\n", "a\u200b", b"sample", None):
            same = replace(PLAN, image_ref=bad)
            self.reject(replace(REG, image_ref=bad), same, same)

    def test_identical_out_of_range_or_lossy_snapshots(self):
        for name, values in (
            ("cpu_cores", (0, 17, True, 1.0, "1", Decimal("0.099999999999999999999999999999999"),
                           Decimal("16.000000000000000000000000000000001"))),
            ("memory_mb", (63, 65537, True, 512.0, Decimal(512), "512")),
            ("pids_limit", (15, 4097, False, 256.0, Decimal(256), "256")),
        ):
            for value in values:
                bad = replace(PLAN, **{name: value})
                self.reject(snapshot=bad, candidate=bad)
                self.reject(candidate=bad)

    def test_nonfinite_or_in_range_drift_without_decimal_side_effects(self):
        with localcontext(prec=2) as context:
            context.clear_flags()
            for value in ("NaN", "sNaN", "Infinity", "-Infinity"):
                invalid = replace(PLAN, cpu_cores=Decimal(value))
                self.reject(snapshot=invalid, candidate=invalid)
                self.reject(candidate=invalid)
            for name, values in (
                ("cpu_cores", (Decimal("0.999999999999999999999999999999999"), Decimal("1.00000000000000000001"))),
                ("memory_mb", (511, 513)), ("pids_limit", (255, 257)),
            ):
                for value in values:
                    self.reject(candidate=replace(PLAN, **{name: value}))
            self.assertFalse(any(context.flags.values()))

    def test_no_lookalike_methods_called(self):
        calls = []

        def touch(*args):
            calls.append(True)
            raise RuntimeError

        class Number(Decimal):
            is_finite = __eq__ = __le__ = __ge__ = touch

        class Text(str):
            __eq__ = __ne__ = __getattribute__ = touch

        class Extended(pl.ProvisionLimits):
            __slots__ = ("extra",)

        self.reject(registration=replace(REG, image_ref=Text(IMAGE)))
        self.reject(snapshot=replace(PLAN, cpu_cores=Number("1")))
        self.reject(candidate=replace(PLAN, image_ref=Text(IMAGE)))
        self.reject(candidate=Extended(B, IMAGE, 1, 512, 256))
        self.assertEqual(calls, [])

    def test_internal_failure_is_silent(self):
        output = io.StringIO()
        with (
            redirect_stdout(output), redirect_stderr(output), self.assertNoLogs(),
            patch.object(pl, "_valid", side_effect=RuntimeError(IMAGE)) as check,
        ):
            self.reject()
            check.assert_called_once()
        self.assertEqual(output.getvalue(), "")
