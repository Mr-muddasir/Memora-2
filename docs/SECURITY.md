# Memora Security Checklist (PRD §13, OWASP API Top 10 & MASVS-L1)

## Controls implemented in Phase 0
- [x] **Fail-fast secrets & config**: `Settings` enforces ≥ 32-char secrets and rejects `local`/`fake` adapters in production. No secrets in git (`.gitignore` excludes `.env`, keys, `google-services.json`, keystores).
- [x] **Centralized RBAC + Care-Link Policy**: `app/domain/access_policy.py` encodes SRDS Table 2.2 as immutable data with 100% table-driven test coverage (1,008 matrix cells). `AccessService` checks link state fresh on every call (FR-M2-08) and hides unauthorized direct ID lookups as `404` (BOLA/IDOR defence).
- [x] **Care-link state machine**: `app/domain/care_link_state.py` enforces allowed transitions and party ownership (32 cells tested).
- [x] **JWT verification**: `JwksTokenVerifier` (RS256/ES256/EdDSA, `aud`, `iss`, `exp`, `role=authenticated`, throttled JWKS refresh) and `LocalTokenVerifier` (dev/tests only).
- [x] **No content in logs (FR-BE-10, NFR-SEC-13)**: `app/common/logging.py` redacts sensitive keys recursively, masks emails/Bearer/JWTs in free text, hashes user IDs with HMAC-SHA256, and logs route templates instead of raw paths/queries.
- [x] **Input & transport hardening**: Strict body-size cap middleware (handles chunked bodies), security headers (`nosniff`, `DENY`, `no-referrer`, `no-store`, CSP, HSTS in production), Mongo `$` operator rejection, owner-scoped Mongo base repository, Redis-backed rate limiting.
- [x] **Database-level role immutability (FR-M1-10)**: Postgres trigger `trg_profiles_immutable_role` prevents role updates.

## Planned in upcoming phases
- [ ] Phase 1: Argon2 password hashing (local auth), top-10k common password rejection, generic login/reset/link-request messages (no account enumeration), two-account isolation integration tests on every endpoint.
- [ ] Phase 3–5: Magic-byte upload validation, EXIF-read + image re-encoding, prompt-injection red-team suite, LLM consent gate.
- [ ] Phase 9: Full OWASP API Top 10 & MASVS-L1 audit, `pip-audit` / `osv-scanner` clean run, release APK obfuscation (`--obfuscate --split-debug-info`), `android:allowBackup="false"` verification.
