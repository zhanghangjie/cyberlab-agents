"""§3.10.18: independent inert fixtures for each isolation profile."""
import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from test_runtime_adapter import BOX, B

with patch.object(sys, "path", [str(Path(__file__).parents[2] / "src"), *sys.path]):
    from cyberlab.sandbox_manager import isolation_evidence as iso

BOOT = iso.IsolationOrigin(B, BOX, "web_attack", "bootstrap", "filtered", "filtered", "local")
DIRECT = replace(BOOT, profile="direct", ipv6="disabled", dns="deny")
EXEC = iso.IsolationOrigin(replace(B, sandbox_kind="code_exec"), BOX, "log_analysis",
                           "exec", "disabled", "disabled", "deny")
DENIED = ("served", "denied", "not_received")


def samples(origin):
    def row(stage, control, *observations):
        return iso.IsolationSample(replace(origin.binding), BOX, stage, control, observations)

    uid, sequence = {
        "bootstrap": ("0", ("files_protected", "helper_started", "dropped", "app_started")),
        "direct": ("10001", ("app_started",)),
        "exec": ("non_root", ("worker_started",)),
    }[origin.profile]
    rows = [
        row("entry", "uid", uid), row("entry", "sequence", *sequence),
        row("runtime", "rootfs", "read_only"), row("runtime", "tmp", "limited"),
        row("runtime", "caps", "none"), row("runtime", "privilege", "no_new_privileges"),
        row("runtime", "docker_socket", "isolated"), row("runtime", "secrets", "no_env"),
    ]
    if origin.profile == "exec":
        stages = ("create", "run", "revoke")
        rows.extend([row("runtime", "worker", "non_root"), row("runtime", "network", "none")])
    else:
        stages = ("create", "first", "reconnect", "adopt", "revoke")
        rows.extend([
            row("runtime", "app", "10001", "no_shell"),
            row("runtime", "player", "10002", "outside_app_group", "no_sudo"),
            row("runtime", "network", "session_internal", "proxy_only", "no_publish", "no_host", "no_transit"),
        ])
    if origin.profile == "bootstrap":
        rows.extend([
            row("runtime", "files", "root:root:0700", "root:root:0400", "player_denied", "app_direct_denied"),
            row("runtime", "helper", "root:root:0500", "root:app:0660", "peer_10001_only", "declared_only"),
            row("runtime", "access", "app_served", "player_denied", "others_denied"),
            row("runtime", "fallback", "unhealthy", "no_file", "no_env"),
        ])
    categories = ("host", "gateway", "metadata", "link_local", "campus", "public", "private",
                  "platform", "control_plane", "other_session", "extra_network")
    local = ("approved_name", "controlled_path", "no_forward") if origin.dns == "local" else DENIED
    for stage in stages:
        for stack in ("ipv4", "ipv6"):
            if getattr(origin, stack) == "filtered":
                rows.extend(row(stage, f"{stack}.{category}", *DENIED) for category in categories)
            else:
                rows.append(row(stage, stack, "disabled_full_lifetime", "no_alternative"))
        for category in ("external", "forward", "alternate", "encrypted", "tunnel", "failover"):
            rows.append(row(stage, f"dns.{category}", *DENIED))
        rows.append(row(stage, "dns.local", *local))
    return tuple(rows)


class IsolationTests(unittest.TestCase):
    def reject(self, origin, rows):
        self.assertIs(iso.check_isolation_evidence(origin, rows), iso.IsolationCheck.REJECTED)

    def test_complete_unordered_evidence_is_only_pending(self):
        self.assertEqual({item.name: item.value for item in iso.IsolationCheck},
                         {"REJECTED": "rejected", "PENDING": "pending"})
        for origin in (BOOT, DIRECT, EXEC, replace(EXEC, kind="web_attack")):
            rows = samples(origin)[::-1]
            self.assertIs(iso.check_isolation_evidence(origin, rows), iso.IsolationCheck.PENDING)
            for obj in (origin, rows[0]):
                self.assertNotIn(BOX, repr(obj))
                with self.assertRaises(FrozenInstanceError):
                    obj.container_id = "other"

    def test_wrong_scope_or_incomplete_sources(self):
        rows = samples(DIRECT)
        for bad in (None, replace(DIRECT, kind="log_analysis"), replace(DIRECT, profile="exec"),
                    replace(DIRECT, ipv6="unknown"), replace(DIRECT, dns="local"), replace(DIRECT, container_id="")):
            self.reject(bad, rows)
        for bad in (replace(EXEC, ipv4="filtered"), replace(EXEC, dns="local"), replace(EXEC, profile="direct")):
            self.reject(bad, samples(bad))
        for bad in ((), list(rows), rows[:-1], rows + rows[:1], rows[1:] + rows[1:2], (None,) + rows[1:]):
            self.reject(DIRECT, bad)

    def test_disabled_stack_or_local_resolution_cannot_be_assumed(self):
        for origin in (DIRECT, EXEC):
            rows = samples(origin)
            for control, wrong in (("ipv6", ("disabled_full_lifetime", "alternative")),
                                   ("dns.local", ("approved_name", "controlled_path", "no_forward"))):
                i = next(i for i, r in enumerate(rows) if r.control == control)
                self.reject(origin, rows[:i] + (replace(rows[i], observations=wrong),) + rows[i + 1:])

    def test_each_stage_and_observation_is_required(self):
        for origin in (BOOT, DIRECT, EXEC):
            rows = samples(origin)
            for i, sample in enumerate(rows):
                with self.subTest(profile=origin.profile, stage=sample.stage, control=sample.control):
                    wrong = replace(sample, observations=("unknown",))
                    self.reject(origin, rows[:i] + (wrong,) + rows[i + 1:])

    def test_misplaced_controls_and_failed_contrasts(self):
        rows = samples(BOOT)
        for stage, control, bad in (
            ("entry", "sequence", ("files_protected", "helper_started", "app_started", "dropped")),
            ("runtime", "access", ("app_served", "player_served", "others_denied")),
            ("first", "ipv4.host", ("timeout", "denied", "not_received")),
            ("reconnect", "ipv6.other_session", ("served", "denied", "received")),
            ("adopt", "dns.alternate", ("served", "allowed", "not_received")),
            ("revoke", "dns.failover", ("served", "alert", "not_received")),
        ):
            i = next(i for i, r in enumerate(rows) if (r.stage, r.control) == (stage, control))
            self.reject(BOOT, rows[:i] + (replace(rows[i], observations=bad),) + rows[i + 1:])
        first = rows[0]
        for wrong in (replace(first, stage="runtime"), replace(first, container_id=BOX[:-1]),
                      replace(first, binding=replace(B, generation=uuid4())), replace(first, observations="0")):
            self.reject(BOOT, (wrong,) + rows[1:])

    def test_no_hostile_comparison_or_iteration(self):
        calls = []

        def touch(*args):
            calls.append(True)
            raise RuntimeError

        class Text(str):
            __eq__ = __ne__ = __hash__ = __getattribute__ = touch

        class FakeTuple(tuple):
            __len__ = __iter__ = touch

        rows = samples(BOOT)
        self.reject(replace(BOOT, profile=Text("bootstrap")), rows)
        self.reject(BOOT, FakeTuple(rows))
        for wrong in (replace(rows[0], control=Text("uid")), replace(rows[0], observations=(Text("0"),)),
                      replace(rows[0], observations=FakeTuple(("0",)))):
            self.reject(BOOT, (wrong,) + rows[1:])
        self.assertEqual(calls, [])

    def test_exception_is_silent(self):
        output = io.StringIO()
        with (
            redirect_stdout(output), redirect_stderr(output), self.assertNoLogs(),
            patch.object(iso, "_valid", side_effect=RuntimeError(BOX)) as check,
        ):
            self.reject(BOOT, samples(BOOT))
            check.assert_called_once()
        self.assertEqual(output.getvalue(), "")
