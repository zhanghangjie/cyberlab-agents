"""§6.9: read synthetic inventory and evidence independently. Neither outcome grants authority."""
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from types import MethodType
from uuid import UUID, uuid4

from .cleanup_evidence import ResourceEvidence, _valid_target
from .recovery import ClaimEvidence, _confirmed, _key, _uuid, _valid_record
from .runtime import RuntimeBinding, _valid
from .verifier_record import (
    VerifierExpectation,
    VerifierRecord,
    VerifierRejection,
    _matches,
    inspect_verifier_record,
)


@dataclass(frozen=True, slots=True, repr=False)
class VerifierManifest:
    snapshot_id: UUID
    page_count: int
    observed_at: int
    expected: VerifierExpectation


@dataclass(frozen=True, slots=True, repr=False)
class VerifierPage:
    snapshot_id: UUID
    page_no: int
    page_count: int
    record: VerifierRecord


@dataclass(frozen=True, slots=True, repr=False)
class VerifierSources:
    inventory: Callable[[UUID, UUID, int, int], VerifierManifest | None]
    page: Callable[[UUID, UUID, int], VerifierPage | None]


@dataclass(frozen=True, slots=True, repr=False)
class LocalReview:
    rejection: VerifierRejection
    page_count: int
    claim_count: int
    resource_count: int


_INVALID = LocalReview(VerifierRejection.INVALID, 0, 0, 0)


def _distinct(a, b):
    return callable(a) and callable(b) and a is not b and not (
        type(a) is MethodType and type(b) is MethodType
        and a.__self__ is b.__self__ and a.__func__ is b.__func__
    )


def _manifest(m, binding, request, root, start, deadline, returned):
    if type(m) is not VerifierManifest or type(m.expected) is not VerifierExpectation:
        return False
    e = m.expected
    return (
        _uuid(m.snapshot_id) and type(m.observed_at) is int and start <= m.observed_at <= returned
        and _uuid(e.request_id) and e.request_id == request and _valid(e.binding) and e.binding == binding
        and _uuid(e.parent_intent_id) and e.parent_intent_id == root
        and type(e.started_at) is int and e.started_at == start
        and type(e.deadline) is int and e.deadline == deadline
        and _uuid(e.sm_id) and _uuid(e.verifier) and e.verifier != e.sm_id
        and type(e.claims) is tuple and bool(e.claims) and type(e.targets) is tuple and len(e.targets) == 3
        and type(m.page_count) is int and 1 <= m.page_count <= len(e.claims) + 3
        and all(_valid_record(c, binding) and c.executor != e.verifier for c in e.claims)
        and len({_key(c) for c in e.claims}) == len(e.claims)
        and all(_valid_target(t, binding, root) for t in e.targets)
        and len({t.kind for t in e.targets}) == 3
    )


def _page(p, m, number, now):
    if type(p) is not VerifierPage or type(p.record) is not VerifierRecord:
        return False
    r = p.record
    return (
        _uuid(p.snapshot_id) and p.snapshot_id == m.snapshot_id
        and type(p.page_count) is int and p.page_count == m.page_count
        and type(p.page_no) is int and p.page_no == number
        and _matches(m.expected, r, now) and r.observed_at == m.observed_at
        and type(r.claim_evidence) is tuple and type(r.resources) is tuple
        and bool(r.claim_evidence or r.resources)
    )


class _Remaining:
    """Track unused keys and the admissible time window across unordered fragments."""

    def __init__(self, manifest):
        e = manifest.expected
        self.excluded = {e.sm_id, *(c.executor for c in e.claims)}
        self.targets = {t.kind: t for t in e.targets}
        self.latest_end = max(c.revoked_at for c in e.claims)
        self.earliest_resource = manifest.observed_at
        self.claims = {}
        rounds, following = {}, {}
        for c in sorted(e.claims, key=_key, reverse=True):
            key = _key(c)
            if rounds.setdefault(c.intent_id, c.attempt_no) != c.attempt_no:
                raise ValueError
            limit = following.get(key[:3])
            if c.revoked_at > manifest.observed_at or (limit is not None and c.revoked_at > limit):
                raise ValueError
            self.claims[key] = c, limit
            following[key[:3]] = c.claimed_at

    def consume(self, record, pages_left):
        for item in record.claim_evidence:
            if type(item) is not ClaimEvidence or not _valid_record(item.record, record.binding):
                return False
            expected, limit = self.claims.pop(_key(item.record), (None, None))
            if expected != item.record or not _confirmed(item, record.observed_at):
                return False
            if item.revocation_verifier in self.excluded or item.external_verifier in self.excluded:
                return False
            if limit is not None and (item.external_result != "not_executed" or item.external_verified_at > limit):
                return False
            self.latest_end = max(self.latest_end, item.external_verified_at)
        for item in record.resources:
            if type(item) is not ResourceEvidence:
                return False
            if not _valid_target(item.target, record.binding, record.parent_intent_id):
                return False
            if self.targets.pop(item.target.kind, None) != item.target:
                return False
            result = "released" if item.target.applicable else "not_applicable"
            if (
                type(item.result) is not str or item.result != result
                or not _uuid(item.verifier) or item.verifier in self.excluded
                or type(item.verified_at) is not int or item.verified_at > record.observed_at
            ):
                return False
            self.earliest_resource = min(self.earliest_resource, item.verified_at)
        remaining = len(self.claims) + len(self.targets)
        if self.latest_end > self.earliest_resource:
            return False
        return remaining >= pages_left if pages_left else remaining == 0


class LocalVerifier:
    __slots__ = ("_original", "_resolve")

    def __init__(self, resolve: Callable[[], VerifierSources | None] | None):
        self._resolve = self._original = resolve

    def review(self, binding: RuntimeBinding, parent_intent_id: UUID, deadline: int) -> LocalReview:
        now = 0
        sources = inventory = read_page = None

        def tick():
            nonlocal now
            ns = time.monotonic_ns()
            if type(ns) is not int or not now <= ns // 1000 < deadline:
                raise ValueError
            now = ns // 1000
            return now

        def check_source():
            nonlocal sources, inventory, read_page
            if self._resolve is not self._original:
                raise ValueError
            current = self._original()
            if self._resolve is not self._original:
                raise ValueError
            if sources is None:
                if type(current) is not VerifierSources or not _distinct(current.inventory, current.page):
                    raise ValueError
                sources, inventory, read_page = current, current.inventory, current.page
            elif current is not sources or current.inventory is not inventory or current.page is not read_page:
                raise ValueError
            tick()

        try:
            if not _valid(binding) or not _uuid(parent_intent_id):
                return _INVALID
            if type(deadline) is not int or self._resolve is None:
                return _INVALID
            request, start = uuid4(), tick()
            if not _uuid(request) or request.version != 4:
                return _INVALID
            args = request, parent_intent_id, start, deadline
            check_source()
            first = inventory(*args)
            if not _manifest(first, binding, *args, tick()):
                return _INVALID
            remaining = _Remaining(first)
            claims, resources = [], []
            for number in range(1, first.page_count + 1):
                check_source()
                page = read_page(request, parent_intent_id, number)
                if not _page(page, first, number, tick()):
                    return _INVALID
                if not remaining.consume(page.record, first.page_count - number):
                    return _INVALID
                claims.extend(page.record.claim_evidence)
                resources.extend(page.record.resources)

            check_source()
            last = inventory(*args)
            if not _manifest(last, binding, *args, tick()):
                return _INVALID
            merged = replace(page.record, claim_evidence=tuple(claims), resources=tuple(resources))
            # Nested values must pass §6.8 on both sides before any whole-manifest comparison.
            for manifest in (first, last):
                if inspect_verifier_record(manifest.expected, merged, now) is not VerifierRejection.UNTRUSTED:
                    return _INVALID
            if first != last:
                return _INVALID
            check_source()
            return LocalReview(VerifierRejection.UNTRUSTED, first.page_count, len(claims), 3)
        except Exception:  # noqa: BLE001 - §6.9 rejects every ordinary failure without exposing source details.
            return _INVALID
