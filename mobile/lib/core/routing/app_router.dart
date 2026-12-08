import 'package:flutter/foundation.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/illustration.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/core/widgets/app_button.dart';
import 'package:memora/features/gallery/gallery_screen.dart';

/// Matches backend `Role` enum (FR-M1-01, FR-M1-10).
enum UserRole { patient, doctor, caretaker }

/// Minimal auth session state used by the router guard.
sealed class AuthSession {
  const new();
}

final class UnauthenticatedSession extends AuthSession {
  const new();
}

final class UnverifiedSession extends AuthSession {
  const new({required this.email});
  final String email;
}

final class AuthenticatedSession extends AuthSession {
  const new({
    required this.userId,
    required this.role,
    required this.name,
  });

  final String userId;
  final UserRole role;
  final String name;
}

abstract final class AppRoutes {
  static const login = '/login';
  static const verifyEmail = '/verify-email';
  static const patientHome = '/patient';
  static const doctorHome = '/doctor';
  static const caretakerHome = '/caretaker';
  static const gallery = '/gallery';

  static String homeFor(UserRole role) => switch (role) {
        UserRole.patient => patientHome,
        UserRole.doctor => doctorHome,
        UserRole.caretaker => caretakerHome,
      };
}

/// Pure redirect function so it can be unit-tested exhaustively (PRD §11.1).
/// Enforces:
/// - unauthenticated -> /login (except /gallery in debug builds)
/// - unverified -> /verify-email
/// - authenticated -> own role subtree only (cross-role deep links redirected home)
String? resolveRouteRedirect({
  required AuthSession session,
  required String location,
  bool allowDebugGallery = kDebugMode,
}) {
  if (allowDebugGallery && location == AppRoutes.gallery) {
    return null;
  }

  return switch (session) {
    UnauthenticatedSession() =>
      location == AppRoutes.login ? null : AppRoutes.login,
    UnverifiedSession() =>
      location == AppRoutes.verifyEmail ? null : AppRoutes.verifyEmail,
    AuthenticatedSession(:final role) => _guardRoleRoute(role, location),
  };
}

String? _guardRoleRoute(UserRole role, String location) {
  final prefix = AppRoutes.homeFor(role);
  if (location == prefix || location.startsWith('$prefix/')) {
    return null;
  }
  return prefix;
}

GoRouter createAppRouter({
  required ValueListenable<AuthSession> sessionListenable,
  String? initialLocation,
}) {
  return GoRouter(
    initialLocation: initialLocation ?? AppRoutes.login,
    refreshListenable: sessionListenable,
    redirect: (_, state) => resolveRouteRedirect(
      session: sessionListenable.value,
      location: state.matchedLocation,
    ),
    routes: [
      GoRoute(
        path: AppRoutes.login,
        builder: (context, _) => const _Phase0LandingScreen(),
      ),
      GoRoute(
        path: AppRoutes.verifyEmail,
        builder: (context, _) => const _RoleHomePlaceholder(
          title: 'Verify your email',
          subtitle: 'Check your inbox for the verification link.',
        ),
      ),
      GoRoute(
        path: AppRoutes.patientHome,
        builder: (context, _) => const _RoleHomePlaceholder(
          title: 'Patient Home',
          subtitle: 'Phase 1 & 2 will connect your memories and search here.',
        ),
      ),
      GoRoute(
        path: AppRoutes.doctorHome,
        builder: (context, _) => const _RoleHomePlaceholder(
          title: 'Doctor Home',
          subtitle: 'Phase 1 & 8 will connect your linked patients here.',
        ),
      ),
      GoRoute(
        path: AppRoutes.caretakerHome,
        builder: (context, _) => const _RoleHomePlaceholder(
          title: 'Caretaker Home',
          subtitle: 'Phase 1 & 8 will connect your care summaries here.',
        ),
      ),
      if (kDebugMode)
        GoRoute(
          path: AppRoutes.gallery,
          builder: (context, _) => const GalleryScreen(),
        ),
    ],
  );
}

class _Phase0LandingScreen extends StatelessWidget {
  const new();

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(MemoraSpacing.xl),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 480),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Illustration(IllustrationName.welcome),
                  const SizedBox(height: MemoraSpacing.xl),
                  Text('Memora', style: context.textStyles.displaySmall),
                  const SizedBox(height: MemoraSpacing.xs),
                  Text(
                    'Find your things. Remember what matters.',
                    style: context.textStyles.bodyLarge
                        ?.copyWith(color: context.colors.inkSoft),
                    textAlign: TextAlign.center,
                  ),
                  if (kDebugMode) ...[
                    const SizedBox(height: MemoraSpacing.xl),
                    AppButton(
                      label: 'Open Design Gallery',
                      variant: AppButtonVariant.secondary,
                      expand: true,
                      onPressed: () => context.go(AppRoutes.gallery),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _RoleHomePlaceholder extends StatelessWidget {
  const new({required this.title, required this.subtitle});

  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(MemoraSpacing.xl),
          child: Text(
            subtitle,
            style: context.textStyles.bodyLarge,
            textAlign: TextAlign.center,
          ),
        ),
      ),
    );
  }
}
