"""Repeatable, idempotent account deletion job (FR-BE-11, FR-M1-19, FR-M1-20, NFR-REL-04).

Phase 1 ends all care links, removes the user's profile and auth identity.
Later phases plug in their own `OwnerCleanupHook` callbacks (memories, items,
passages, embeddings, readings, reminders, devices, files).
Note: Doctor-authored consultation transcripts and care notes belong to the
patient (`owner_id = patient_id`) and are NEVER deleted when a Doctor deletes
their account (FR-M1-19).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from uuid import UUID

from app.common.clock import Clock
from app.common.logging import get_logger, hash_user_id
from app.domain.enums import Role
from app.repositories.auth_provider import AuthProvider
from app.repositories.care_link import CareLinkRepository
from app.repositories.user import ProfileRepository

_log = get_logger(__name__)

OwnerCleanupHook = Callable[[UUID, Role], Awaitable[None]]


class UserDeletionRunner:
    """Deletes all data owned by a user in an idempotent, repeatable sequence."""

    def __init__(
        self,
        *,
        auth: AuthProvider,
        profiles: ProfileRepository,
        links: CareLinkRepository,
        clock: Clock,
        cleanup_hooks: Sequence[OwnerCleanupHook] = (),
    ) -> None:
        """Wire auth, profile/link repos, clock, and domain-specific cleanup callbacks."""
        self._auth = auth
        self._profiles = profiles
        self._links = links
        self._clock = clock
        self._hooks = tuple(cleanup_hooks)

    async def delete_account(self, user_id: UUID, role: Role) -> None:
        """Safe to call multiple times if a previous attempt crashed mid-way."""
        uid_hash = hash_user_id(user_id)
        _log.info("account_deletion_started", user_hash=uid_hash, role=role.value)

        # 1. End all pending and active care links immediately (FR-M1-20).
        await self._links.end_all_for_user(user_id, self._clock.now())

        # 2. Run domain cleanup hooks (owned memories, files, readings, reminders, devices).
        for hook in self._hooks:
            await hook(user_id, role)

        # 3. Remove relational profile and auth account.
        await self._profiles.delete(user_id)
        await self._auth.delete_user(user_id)
        _log.info("account_deletion_completed", user_hash=uid_hash)
