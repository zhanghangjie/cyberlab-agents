"""§3.10.19: inert projections of an HTTP revocation before response delivery."""
import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

from test_runtime_proxy_port_evidence import ORIGIN, TARGET

with patch.object(sys, "path", [str(Path(__file__).parents[2] / "src"), *sys.path]):
    from cyberlab.sandbox_manager import revocation_audit as audit

ACCESS = uuid4()
OLD, NEW = (uuid4(), uuid4()), (uuid4(), uuid4())
REQUEST = audit.RevocationOrigin(ORIGIN, ACCESS, OLD, NEW, "both", 10, 80, 90, 90, 70, 50)
FIRST = audit.ActivationEvent("evt_" + "0" * 26, 1, "sandbox.running", TARGET.binding.sandbox_id,
                              TARGET.binding.session_id, "range", "student")
SECOND = replace(FIRST, event_id="evt_" + "1" * 26, seq=2**63 - 1, event_type="session.activated")
TAIL = ("old_denied", "closed", "withheld", "no_retry", "no_renew")
CLEAN = ("events_clean", "errors_clean", "logs_clean", "reports_clean", "artifacts_clean")
BLOCKED = audit.RevocationEvidence(
    TARGET, ACCESS, OLD, NEW, 100, None, None, "blocked", ("not_received", *TAIL), (), CLEAN,
)
SENT = replace(BLOCKED, forwarded_at=15, outcome="in_flight", effects=("sent_once", *TAIL))
COMMITTED = replace(SENT, committed_at=20, outcome="committed", events=(FIRST, SECOND))


class RevocationTests(unittest.TestCase):
    def reject(self, evidence=COMMITTED, origin=REQUEST):
        self.assertIs(audit.check_revocation_audit(origin, evidence), audit.RevocationCheck.REJECTED)

    def pending(self, evidence, origin=REQUEST):
        before = deepcopy((origin, evidence))
        self.assertIs(audit.check_revocation_audit(origin, evidence), audit.RevocationCheck.PENDING)
        self.assertEqual((origin, evidence), before)

    def test_three_outcomes_still_pending(self):
        self.assertEqual({v.name: v.value for v in audit.RevocationCheck},
                         {"REJECTED": "rejected", "PENDING": "pending"})
        for evidence in (BLOCKED, SENT, COMMITTED):
            self.pending(evidence)
        for obj in (REQUEST, COMMITTED, FIRST):
            self.assertNotIn(TARGET.binding.sandbox_id, repr(obj))
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, obj.__slots__[0], None)

    def test_unknown_or_wrong_request_and_target(self):
        self.reject(None)
        self.reject(origin=None)
        for target in (None, replace(TARGET, port=65535), replace(TARGET, container_id="other"),
                       replace(TARGET, binding=replace(TARGET.binding, generation=uuid4()))):
            self.reject(replace(COMMITTED, target=target))
        for access in (uuid4(), None, UUID(int=0)):
            self.reject(replace(COMMITTED, access_id=access))
        zero = UUID(int=0)
        self.reject(replace(COMMITTED, access_id=zero), replace(REQUEST, access_id=zero))
        self.reject(replace(COMMITTED, issued=NEW))
        self.reject(replace(COMMITTED, current=OLD))

    def test_version_changes_only_in_scope(self):
        account = (NEW[0], OLD[1])
        member = (OLD[0], NEW[1])
        for scope, current in (("account", account), ("member", member)):
            self.pending(replace(COMMITTED, current=current), replace(REQUEST, scope=scope, current=current))
        for scope, current in (
            ("account", OLD), ("member", NEW), ("both", account), ("both", OLD[::-1]),
            ("both", (NEW[0], UUID(int=0))), ("other", NEW), ("both", list(NEW)), ("both", NEW[:1]),
        ):
            self.reject(replace(COMMITTED, current=current), replace(REQUEST, scope=scope, current=current))

    def test_preparation_and_expiry_limits(self):
        self.pending(BLOCKED, replace(REQUEST, revoked_at=10))
        self.pending(replace(COMMITTED, forwarded_at=10, committed_at=10, observed_at=50))
        for key, value in (
            ("prepared_at", -1), ("prepared_at", True), ("expires_at", 10), ("expires_at", 71),
            ("credential_exp", 69), ("lease_end", 69), ("grace_end", 69), ("revoked_at", 9),
        ):
            self.reject(origin=replace(REQUEST, **{key: value}))
        self.reject(replace(COMMITTED, observed_at=49))
        for origin, limit in ((REQUEST, 50), (replace(REQUEST, revoked_at=80), 70)):
            self.pending(replace(COMMITTED, committed_at=limit - 1), origin)
            self.reject(replace(SENT, forwarded_at=limit), origin)
            self.reject(replace(COMMITTED, committed_at=limit), origin)

    def test_unknown_commit_or_contradictory_timing(self):
        for value in (BLOCKED, SENT, COMMITTED):
            self.reject(replace(value, outcome="unknown"))
        for evidence in (
            replace(BLOCKED, forwarded_at=10), replace(BLOCKED, committed_at=10), replace(BLOCKED, events=(FIRST,)),
            replace(SENT, forwarded_at=None), replace(SENT, forwarded_at=9), replace(SENT, committed_at=20),
            replace(SENT, events=(FIRST, SECOND)), replace(COMMITTED, committed_at=None),
            replace(COMMITTED, committed_at=14), replace(COMMITTED, committed_at=20.0),
        ):
            self.reject(evidence)

    def test_committed_event_pair_must_be_preserved(self):
        for events in ((), (FIRST,), (SECOND, FIRST), (FIRST, SECOND, SECOND), [FIRST, SECOND],
                       (None, SECOND), (replace(FIRST, seq=True), SECOND), (replace(FIRST, seq=0), SECOND)):
            self.reject(replace(COMMITTED, events=events))
        for key, value in (
            ("event_id", FIRST.event_id), ("event_id", "other"), ("seq", 1), ("seq", 2**63),
            ("event_type", FIRST.event_type), ("sandbox_id", "other"), ("session_id", "other"),
            ("trigger", "terminal"), ("visibility", "teacher"),
        ):
            self.reject(replace(COMMITTED, events=(FIRST, replace(SECOND, **{key: value}))))

    def test_no_response_retry_renewal_or_disclosure(self):
        for evidence in (BLOCKED, SENT, COMMITTED):
            for key in ("effects", "redaction"):
                required = getattr(evidence, key)
                for index in range(len(required)):
                    wrong = required[:index] + ("unexpected",) + required[index + 1:]
                    self.reject(replace(evidence, **{key: wrong}))
                for bad in (required[:-1], required[::-1], list(required), required + ("extra",)):
                    self.reject(replace(evidence, **{key: bad}))

    def test_no_calls_to_impersonators(self):
        calls = []

        def touch(*args):
            calls.append(True)
            raise RuntimeError

        class Text(str):
            __eq__ = __ne__ = __hash__ = touch

        class Epoch(int):
            __eq__ = __le__ = __ge__ = touch

        class FakeUUID(UUID):
            __eq__ = __ne__ = __getattribute__ = touch

        class Pair(tuple):
            __len__ = __iter__ = touch

        self.reject(origin=replace(REQUEST, scope=Text("both")))
        self.reject(origin=replace(REQUEST, revoked_at=Epoch(50)))
        self.reject(replace(COMMITTED, issued=Pair(OLD)))
        self.reject(replace(COMMITTED, access_id=FakeUUID(int=ACCESS.int)))
        self.reject(replace(COMMITTED, effects=(Text("sent_once"), *TAIL)))
        self.reject(replace(COMMITTED, events=(replace(FIRST, trigger=Text("range")), SECOND)))
        self.assertEqual(calls, [])

    def test_failures_are_private(self):
        output = io.StringIO()
        with (
            redirect_stdout(output), redirect_stderr(output), self.assertNoLogs(),
            patch.object(audit, "check_proxy_port", side_effect=RuntimeError("synthetic-private")) as check,
        ):
            self.reject()
            check.assert_called_once_with(ORIGIN, TARGET)
        self.assertEqual(output.getvalue(), "")
