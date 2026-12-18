"""§6.11: adapt two local, synthetic sources to a single non-authorizing review."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from threading import Lock
from uuid import UUID

from .runtime import RuntimeBinding
from .verifier_record import VerifierExpectation, VerifierRecord
from .verifier_source import (
    _INVALID,
    LocalReview,
    LocalVerifier,
    VerifierManifest,
    VerifierPage,
    VerifierSources,
    _distinct,
)


@dataclass(frozen=True, slots=True, repr=False)
class ObservationSnapshot:
    snapshot_id: UUID
    record: VerifierRecord


@dataclass(frozen=True, slots=True, repr=False)
class SourcePair:
    inventory: Callable[[UUID, UUID, int, int], VerifierManifest | None]
    observe: Callable[[UUID, UUID], ObservationSnapshot | None]


class LocalVerifierSources:
    """Pin the assembly, never a request, snapshot or trust decision."""

    __slots__ = ("_lock", "_original", "_resolve")

    def __init__(self, resolve: Callable[[], SourcePair | None] | None):
        self._resolve = self._original = resolve
        self._lock = Lock()

    def review(self, binding: RuntimeBinding, parent_intent_id: UUID, deadline: int) -> LocalReview:
        if not self._lock.acquire(blocking=False):
            return _INVALID
        try:
            return self._review_once(binding, parent_intent_id, deadline)
        except Exception:  # noqa: BLE001 - no source details may escape the verifier.
            return _INVALID
        finally:
            self._lock.release()

    def _review_once(self, binding: RuntimeBinding, parent_intent_id: UUID, deadline: int) -> LocalReview:
        original = self._original
        pair = inventory = observe = snapshot = None
        count = 0

        def read_inventory(request, root, start, end):
            nonlocal count
            manifest = inventory(request, root, start, end)
            if (
                type(manifest) is not VerifierManifest
                or type(manifest.expected) is not VerifierExpectation
                or type(manifest.expected.claims) is not tuple
                or type(manifest.page_count) is not int
                or manifest.page_count != len(manifest.expected.claims) + 3
            ):
                return None
            count = manifest.page_count
            return manifest

        def read_page(request, root, number):
            nonlocal snapshot
            if number == 1:
                snapshot = observe(request, root)
                if type(snapshot) is not ObservationSnapshot or type(snapshot.record) is not VerifierRecord:
                    return None
            record = snapshot.record
            claims, resources = record.claim_evidence, record.resources
            if type(claims) is not tuple or type(resources) is not tuple:
                return None
            total = len(claims) + len(resources)
            if total != count:
                return None

            # Leave all observation headers intact for LocalVerifier's independent checks.
            index = number - 1
            if index < len(claims):
                fragment = replace(record, claim_evidence=(claims[index],), resources=())
            else:
                fragment = replace(record, claim_evidence=(), resources=(resources[index - len(claims)],))
            return VerifierPage(snapshot.snapshot_id, number, total, fragment)

        sources = VerifierSources(read_inventory, read_page)

        def resolve():
            nonlocal pair, inventory, observe
            if original is None or self._resolve is not original or self._original is not original:
                return None
            current = original()
            if self._resolve is not original or self._original is not original or type(current) is not SourcePair:
                return None
            if pair is None:
                if not _distinct(current.inventory, current.observe):
                    return None
                pair, inventory, observe = current, current.inventory, current.observe
            elif current is not pair or current.inventory is not inventory or current.observe is not observe:
                return None
            return sources

        try:
            return LocalVerifier(resolve).review(binding, parent_intent_id, deadline)
        finally:
            pair = inventory = observe = snapshot = None
