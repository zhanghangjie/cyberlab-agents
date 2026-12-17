"""§3.10.16: synthetic strings only, no filesystem operations."""
import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from test_runtime_adapter import B

with patch.object(sys, "path", [str(Path(__file__).parents[2] / "src"), *sys.path]):
    from cyberlab.sandbox_manager import file_protection as fp


def entry(name):
    return fp.DeclaredFile(name, "/run/cyberlab/flags/" + name, "root", "root", "0400")


FIRST, SECOND = entry("sample-one"), entry("sample.two")
PLAN = fp.FilePlan(B, "web_attack", "root", "app", "player", 2, (FIRST, SECOND))
EMPTY = replace(PLAN, entrypoint_user="app", declared_count=0, files=())


class FileProtectionTests(unittest.TestCase):
    def reject(self, plan):
        self.assertIs(fp.check_file_protection(plan, plan), fp.FileCheck.REJECTED)
        self.assertIs(fp.check_file_protection(PLAN, plan), fp.FileCheck.REJECTED)

    def test_consistency_is_not_authority(self):
        self.assertEqual({item.name: item.value for item in fp.FileCheck},
                         {"REJECTED": "rejected", "PENDING": "pending"})
        for plan in (PLAN, EMPTY, replace(PLAN, files=(entry("sample%2Fid"), SECOND))):
            other = deepcopy(plan)
            self.assertIs(fp.check_file_protection(plan, other), fp.FileCheck.PENDING)
            self.assertEqual(plan, other)
        for obj in (PLAN, FIRST):
            self.assertNotIn(FIRST.flag_id, repr(obj))
            self.assertFalse(hasattr(obj, "__dict__"))
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, obj.__slots__[0], None)

    def test_valid_but_different_versions_or_files(self):
        for other in (replace(PLAN, binding=replace(B, generation=uuid4())),
                      replace(PLAN, binding=replace(B, scenario_version=2)),
                      replace(PLAN, files=(SECOND, FIRST)), replace(PLAN, files=(FIRST, entry("new"))),
                      replace(PLAN, declared_count=1, files=(FIRST,)), EMPTY):
            self.assertIs(fp.check_file_protection(PLAN, other), fp.FileCheck.REJECTED)
            self.assertIs(fp.check_file_protection(other, PLAN), fp.FileCheck.REJECTED)

    def test_missing_duplicate_or_miscounted(self):
        for bad in (None, {}, replace(EMPTY, files=None), replace(PLAN, files=list(PLAN.files)),
                    replace(PLAN, files=(FIRST, FIRST)), replace(PLAN, files=(FIRST, None)),
                    replace(PLAN, files=(FIRST,), declared_count=True), replace(PLAN, declared_count=2.0),
                    replace(PLAN, declared_count=1), replace(EMPTY, declared_count=-1)):
            self.reject(bad)

    def test_bootstrap_and_identity(self):
        for bad in (replace(PLAN, kind="log_analysis"), replace(PLAN, binding=replace(B, sandbox_kind="code_exec")),
                    replace(PLAN, runtime_user="root"), replace(PLAN, player_user="app"),
                    replace(PLAN, entrypoint_user="app"), replace(EMPTY, entrypoint_user="root")):
            self.reject(bad)

    def test_legacy_paths_redirection_and_permissions(self):
        for bad in (replace(FIRST, path="/var/www/app/flag1"), replace(FIRST, path=SECOND.path),
                    replace(FIRST, path=FIRST.path + "-suffix"), replace(FIRST, owner="app"),
                    replace(FIRST, group="app"), replace(FIRST, mode="0440"), replace(FIRST, mode=400)):
            self.reject(replace(PLAN, files=(bad, SECOND)))

    def test_invalid_filename_even_with_matching_path(self):
        for name in ("", ".", "..", "a/b", "a\\b", "a b", "\t", "\x00", "a\u200b", "xflag{"):
            self.reject(replace(PLAN, files=(entry(name), SECOND)))

    def test_no_hostile_comparison_or_traversal(self):
        calls = []

        def touch(*args):
            calls.append(True)
            raise RuntimeError

        class Text(str):
            __eq__ = __ne__ = __hash__ = __getattribute__ = touch

        class Entries(tuple):
            __len__ = __iter__ = touch

        class Extra(fp.DeclaredFile):
            __slots__ = ("extra",)

        for key in FIRST.__slots__:
            bad = replace(FIRST, **{key: Text(getattr(FIRST, key))})
            self.reject(replace(PLAN, files=(bad, SECOND)))
        extra = Extra(FIRST.flag_id, FIRST.path, FIRST.owner, FIRST.group, FIRST.mode)
        self.reject(replace(PLAN, files=(extra, SECOND)))
        self.reject(replace(PLAN, files=Entries(PLAN.files)))
        self.reject(replace(PLAN, runtime_user=Text("app")))
        self.assertEqual(calls, [])

    def test_exception_is_private(self):
        output = io.StringIO()
        with (
            redirect_stdout(output), redirect_stderr(output), self.assertNoLogs(),
            patch.object(fp, "_valid", side_effect=RuntimeError("synthetic-private")) as check,
        ):
            self.assertIs(fp.check_file_protection(PLAN, PLAN), fp.FileCheck.REJECTED)
            check.assert_called_once()
        self.assertEqual(output.getvalue(), "")
