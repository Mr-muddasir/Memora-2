# Architecture & Design Decisions (ADR Log)

| ID | Date | Decision | Rationale |
|---|---|---|---|
| ADR-001 | 2026-12-08 | **AuthProvider interface with Supabase + Local adapters** | Production uses Supabase Auth (JWKS verification, no passwords stored in backend). Development and automated tests use a local adapter (`AUTH_PROVIDER=local`) with Argon2 password hashing and HS256 JWTs so the full suite runs offline without internet. Production config fails fast if `AUTH_PROVIDER != supabase`. |
| ADR-002 | 2026-12-08 | **Google Gemini API as default `LanguageModel` adapter** | Chosen behind the `LanguageModel` protocol (`LLM_ADAPTER=gemini`, `LLM_MODEL=gemini-2.5-flash`). Swappable via config without touching service code. Tests use `FakeLanguageModel`. |
| ADR-003 | 2026-12-08 | **Hand-authored SVG asset library in `mobile/assets/`** | All 34 icons (24x24, 2px stroke, `currentColor`), 10 light/dark illustrations (240x180, token palette only), and 4 brand SVGs are authored in-repo following DESIGN.md §6 and precompiled with `vector_graphics_compiler`. Dark illustrations are generated deterministically by `tools/make_dark_svgs.py`. |
| ADR-004 | 2026-12-08 | **Pure ASGI middleware & Redis-backed rate limiting** | Body size limits stream without buffering entire uploads in memory; rate-limit counters live in Redis so multiple API containers share limits (stateless API, NFR-SCAL-01). |
| ADR-005 | 2026-12-08 | **Owner-scoped MongoDB repository base class + Postgres immutable-role trigger** | Defence in depth: `OwnerScopedMongoRepository` binds `owner_id` on every query and rejects `$` operators; Postgres trigger `trg_profiles_immutable_role` enforces FR-M1-10 at the database level. |
