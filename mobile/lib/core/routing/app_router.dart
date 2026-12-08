import 'package:flutter/foundation.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/layout/window_class.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/features/gallery/gallery_screen.dart';
import 'package:memora/features/m1_auth/presentation/login_screen.dart';
import 'package:memora/features/m1_auth/presentation/profile_and_about_screens.dart';
import 'package:memora/features/m1_auth/presentation/register_screen.dart';
import 'package:memora/features/m1_auth/presentation/verify_and_reset_screens.dart';
import 'package:memora/features/m2_links/presentation/care_links_screen.dart';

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
  static const register = '/register';
  static const verifyEmail = '/verify-email';
  static const forgotPassword = '/forgot-password';
  static const about = '/about';
  static const patientHome = '/patient';
  static const doctorHome = '/doctor';
  static const caretakerHome = '/caretaker';
  static const gallery = '/gallery';

  static String homeFor(UserRole role) => switch (role) {
        UserRole.patient => patientHome,
        UserRole.doctor => doctorHome,
        UserRole.caretaker => caretakerHome,
      };

  static String linksFor(UserRole role) => '${homeFor(role)}/links';
  static String profileFor(UserRole role) => '${homeFor(role)}/profile';
}

const Set<String> _publicAuthRoutes = {
  AppRoutes.login,
  AppRoutes.register,
  AppRoutes.forgotPassword,
  AppRoutes.about,
};

/// Pure redirect function so it can be unit-tested exhaustively (PRD §11.1).
/// Enforces:
/// - unauthenticated -> /login (except public auth routes & /about, and /gallery in debug)
/// - unverified -> /verify-email (except /about)
/// - authenticated -> own role subtree + /about only (cross-role deep links redirected home)
String? resolveRouteRedirect({
  required AuthSession session,
  required String location,
  bool allowDebugGallery = kDebugMode,
}) {
  if (allowDebugGallery && location == AppRoutes.gallery) {
    return null;
  }
  if (location == AppRoutes.about) {
    return null;
  }

  return switch (session) {
    UnauthenticatedSession() =>
      _publicAuthRoutes.contains(location) ? null : AppRoutes.login,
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
      GoRoute(path: AppRoutes.login, builder: (_, _) => const LoginScreen()),
      GoRoute(path: AppRoutes.register, builder: (_, _) => const RegisterScreen()),
      GoRoute(path: AppRoutes.verifyEmail, builder: (_, _) => const VerifyEmailScreen()),
      GoRoute(path: AppRoutes.forgotPassword, builder: (_, _) => const ForgotPasswordScreen()),
      GoRoute(path: AppRoutes.about, builder: (_, _) => const AboutScreen()),
      ..._roleSubtree(UserRole.patient),
      ..._roleSubtree(UserRole.doctor),
      ..._roleSubtree(UserRole.caretaker),
      if (kDebugMode)
        GoRoute(
          path: AppRoutes.gallery,
          builder: (_, _) => const GalleryScreen(),
        ),
    ],
  );
}

List<RouteBase> _roleSubtree(UserRole role) {
  final base = AppRoutes.homeFor(role);
  return [
    GoRoute(
      path: base,
      builder: (_, _) => _RoleShellHome(role: role),
      routes: [
        GoRoute(path: 'links', builder: (_, _) => const CareLinksScreen()),
        GoRoute(path: 'profile', builder: (_, _) => const ProfileScreen()),
      ],
    ),
  ];
}

class _RoleShellHome extends StatefulWidget {
  const new({required this.role});
  final UserRole role;

  @override
  State<_RoleShellHome> createState() => _RoleShellHomeState();
}

class _RoleShellHomeState extends State<_RoleShellHome> {
  int _index = 0;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final role = widget.role;
    final stripColor = switch (role) {
      UserRole.patient => null,
      UserRole.doctor => c.doctor,
      UserRole.caretaker => c.caretaker,
    };

    final destinations = switch (role) {
      UserRole.patient => const [
          AdaptiveDestination(label: 'Home', icon: AppIconName.home),
          AdaptiveDestination(label: 'Links', icon: AppIconName.links),
          AdaptiveDestination(label: 'Profile', icon: AppIconName.user),
        ],
      UserRole.doctor || UserRole.caretaker => const [
          AdaptiveDestination(label: 'Patients', icon: AppIconName.user),
          AdaptiveDestination(label: 'Care links', icon: AppIconName.links),
          AdaptiveDestination(label: 'Profile', icon: AppIconName.user),
        ],
    };

    final body = switch (_index) {
      1 => const CareLinksScreen(),
      2 => const ProfileScreen(),
      _ => _HomeSummaryPlaceholder(role: role),
    };

    return AdaptiveScaffold(
      destinations: destinations,
      selectedIndex: _index,
      onSelected: (i) => setState(() => _index = i),
      roleStripColor: stripColor,
      body: body,
    );
  }
}

class _HomeSummaryPlaceholder extends StatelessWidget {
  const new({required this.role});
  final UserRole role;

  @override
  Widget build(BuildContext context) {
    final title = switch (role) {
      UserRole.patient => 'Patient Home',
      UserRole.doctor => 'Doctor Home',
      UserRole.caretaker => 'Caretaker Home',
    };
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(MemoraSpacing.xl),
          child: Text(
            'Identity and Care Links are active. Memories, Search, Readings and Reminders arrive in Phases 2–8.',
            style: context.textStyles.bodyLarge,
            textAlign: TextAlign.center,
          ),
        ),
      ),
    );
  }
}
