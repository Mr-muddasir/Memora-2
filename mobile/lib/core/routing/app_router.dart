import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/layout/window_class.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/features/gallery/gallery_screen.dart';
import 'package:memora/features/m10_dashboard/presentation/patient_home_screen.dart';
import 'package:memora/features/m1_auth/presentation/login_screen.dart';
import 'package:memora/features/m1_auth/presentation/profile_and_about_screens.dart';
import 'package:memora/features/m1_auth/presentation/register_screen.dart';
import 'package:memora/features/m1_auth/presentation/verify_and_reset_screens.dart';
import 'package:memora/features/m2_links/presentation/care_links_screen.dart';
import 'package:memora/features/m3_memories/domain/memory_models.dart';
import 'package:memora/features/m3_memories/presentation/add_memory_sheet.dart';
import 'package:memora/features/m3_memories/presentation/memory_detail_screen.dart';
import 'package:memora/features/m3_memories/presentation/memory_editors.dart';
import 'package:memora/features/m3_memories/presentation/voice_recorder_screen.dart';
import 'package:memora/features/m5_search/presentation/search_results_screen.dart';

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

/// Named route paths and role-prefixed path helpers for GoRouter navigation.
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

/// Builds the application [GoRouter] wired to [sessionListenable] for auth and role guards.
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
        if (role == UserRole.patient) ...[
          GoRoute(
            path: 'memories/new-note',
            builder: (_, _) => const TextNoteEditorScreen(),
          ),
          GoRoute(
            path: 'memories/new-transcript',
            builder: (_, _) => const TranscriptEditorScreen(),
          ),
          GoRoute(
            path: 'memories/new-voice',
            builder: (_, _) => const VoiceNoteRecorderScreen(),
          ),
          GoRoute(
            path: 'search',
            builder: (_, state) => SearchResultsScreen(
              initialQuery: state.uri.queryParameters['q'] ?? '',
            ),
          ),
        ],
        if (role == UserRole.doctor) ...[
          GoRoute(
            path: 'patients/:patientId/new-transcript',
            builder: (_, state) => TranscriptEditorScreen(
              patientId: state.pathParameters['patientId'],
            ),
          ),
          GoRoute(
            path: 'patients/:patientId/new-care-note',
            builder: (_, state) => CareNoteEditorScreen(
              patientId: state.pathParameters['patientId']!,
            ),
          ),
        ],
        GoRoute(
          path: 'memories/:memoryId',
          builder: (_, state) => MemoryDetailScreen(
            memoryId: state.pathParameters['memoryId']!,
          ),
        ),
      ],
    ),
  ];
}

/// Role-specific navigation shell hosting Home/Patients, Add (patient), Care links, and Profile tabs.
class _RoleShellHome extends ConsumerStatefulWidget {
  const new({required this.role});
  final UserRole role;

  @override
  ConsumerState<_RoleShellHome> createState() => _RoleShellHomeState();
}

class _RoleShellHomeState extends ConsumerState<_RoleShellHome> {
  int _index = 0;

  Future<void> _onPatientNavSelected(int index) async {
    // Index 1 is the primary "Add" action (S-06, PRD §11.1).
    if (index == 1) {
      final choice = await AddMemorySheet.show(context);
      if (choice == null || !mounted) return;
      switch (choice) {
        case AddMemoryChoice.textNote:
          await Navigator.of(context).push<MemoryItem>(
            MaterialPageRoute(builder: (_) => const TextNoteEditorScreen()),
          );
        case AddMemoryChoice.transcript:
          await Navigator.of(context).push<MemoryItem>(
            MaterialPageRoute(builder: (_) => const TranscriptEditorScreen()),
          );
        case AddMemoryChoice.voiceNote:
          await Navigator.of(context).push<MemoryItem>(
            MaterialPageRoute(builder: (_) => const VoiceNoteRecorderScreen()),
          );
        case AddMemoryChoice.photo:
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
              content: Text('Photo capture arrives in Phase 4.'),
            ),
          );
      }
      return;
    }
    setState(() => _index = index);
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final role = widget.role;
    final stripColor = switch (role) {
      UserRole.patient => null,
      UserRole.doctor => c.doctor,
      UserRole.caretaker => c.caretaker,
    };

    if (role == UserRole.patient) {
      const destinations = [
        AdaptiveDestination(label: 'Home', icon: AppIconName.home),
        AdaptiveDestination(label: 'Add', icon: AppIconName.plus),
        AdaptiveDestination(label: 'Links', icon: AppIconName.links),
        AdaptiveDestination(label: 'Profile', icon: AppIconName.user),
      ];
      final body = switch (_index) {
        2 => const CareLinksScreen(),
        3 => const ProfileScreen(),
        _ => const PatientHomeScreen(),
      };
      return AdaptiveScaffold(
        destinations: destinations,
        selectedIndex: _index,
        onSelected: (i) => unawaited(_onPatientNavSelected(i)),
        body: body,
      );
    }

    const destinations = [
      AdaptiveDestination(label: 'Patients', icon: AppIconName.user),
      AdaptiveDestination(label: 'Care links', icon: AppIconName.links),
      AdaptiveDestination(label: 'Profile', icon: AppIconName.user),
    ];

    final body = switch (_index) {
      1 => const CareLinksScreen(),
      2 => const ProfileScreen(),
      _ => _MemberPatientsPlaceholder(role: role),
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

class _MemberPatientsPlaceholder extends StatelessWidget {
  const new({required this.role});
  final UserRole role;

  @override
  Widget build(BuildContext context) {
    final title = role == UserRole.doctor ? 'Doctor Home' : 'Caretaker Home';
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(MemoraSpacing.xl),
          child: Text(
            'Linked patient dashboards (S-21..S-24) arrive in Phase 8. Use the Care links tab to manage patient links.',
            style: context.textStyles.bodyLarge,
            textAlign: TextAlign.center,
          ),
        ),
      ),
    );
  }
}
