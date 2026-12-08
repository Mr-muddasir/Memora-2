# Requirements Traceability Matrix (PRD §20)

Updated after each phase.

| SRDS group | Phase | Backend implementation | Mobile implementation | Tests | Status |
|---|---|---|---|---|---|
| Access policy (Table 2.2) / FR-M1-18 / FR-BE-03 | Phase 0 | `app/domain/access_policy.py`, `app/services/access.py` | `core/routing/app_router.dart` (role guards) | `tests/unit/test_access_policy.py` (1,008 cells), `test_access_service.py` | Phase 0 Done |
| Link state machine (Fig 5.31) | Phase 0 | `app/domain/care_link_state.py` | — | `tests/unit/test_care_link_state.py` (32 cells) | Phase 0 Done |
| FR-BE-02, FR-BE-09, FR-BE-10, FR-BE-13, NFR-AVAIL-03 | Phase 0 | `app/common/{security,errors,logging,middleware,clock,pagination,rate_limit}.py`, `app/routers/health.py` | `core/network/`, `core/errors/` | `test_security.py`, `test_logging.py`, `test_app_foundation.py`, `test_common_utils.py` | Phase 0 Done |
| DESIGN.md §2–§7, NFR-USAB-02 | Phase 0 | — | `core/theme/`, `core/layout/`, `core/graphics/`, `core/widgets/`, `features/gallery/` | `test/theme_contrast_test.dart`, `test/widgets_test.dart`, `test/router_guard_test.dart` | Phase 0 Done |
| FR-M1-* | Phase 1 | `services/auth.py`, `repositories/{auth_provider,user}.py`, `routers/{auth,profile}.py`, `jobs/delete_user.py`, `domain/password_policy.py` | `features/m1_auth/` (S-01..S-04, S-28, S-29) | `tests/unit/test_auth_and_profile.py`, `test/auth_controller_test.dart`, `test/auth_screens_test.dart` | Phase 1 Done |
| FR-M2-* | Phase 1 | `services/care_link.py`, `repositories/care_link.py`, `routers/links.py` | `features/m2_links/` (S-20) | `tests/unit/test_care_links_api.py`, `test/care_links_test.dart` | Phase 1 Done |
| FR-M3-* | Phase 2 | Planned | Planned | Planned | Pending |
| FR-M4-* | Phase 3 | Planned | Planned | Planned | Pending |
| FR-M5-* | Phase 3, 5 | Planned | Planned | Planned | Pending |
| FR-M6-* | Phase 4 | Planned | Planned | Planned | Pending |
| FR-M7-* | Phase 6 | Planned | Planned | Planned | Pending |
| FR-M8-* | Phase 8 | Planned | Planned | Planned | Pending |
| FR-M9-* | Phase 7 | Planned | Planned | Planned | Pending |
| FR-M10-* | Phase 2, 6, 8 | Planned | Planned | Planned | Pending |
