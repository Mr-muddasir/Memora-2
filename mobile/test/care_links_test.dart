import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/theme/app_theme.dart';
import 'package:memora/features/m1_auth/domain/auth_models.dart';
import 'package:memora/features/m1_auth/presentation/auth_controller.dart';
import 'package:memora/features/m2_links/domain/care_link_models.dart';
import 'package:memora/features/m2_links/presentation/care_links_controller.dart';
import 'package:memora/features/m2_links/presentation/care_links_screen.dart';
import 'package:mocktail/mocktail.dart';

class _MockCareLinkRepository extends Mock implements CareLinkRepository;

class _StaticAuthController extends AuthController {
  new(this._initial);
  final AuthState _initial;
  @override
  AuthState build() => _initial;
}

void main() {
  late _MockCareLinkRepository repo;

  final pendingFromDoctor = CareLinkItem(
    linkId: 'l-1',
    patientId: 'p-1',
    memberId: 'd-1',
    patientName: 'Anna Patient',
    memberName: 'Dr. Lee',
    requesterRole: UserRole.doctor,
    status: CareLinkStatus.pending,
    requestedAt: DateTime.utc(2026, 12, 8, 10),
    visibilitySummary: const ['Text notes', 'Photographs and detected items'],
  );

  setUp(() {
    repo = _MockCareLinkRepository();
  });

  testWidgets('Patient sees pending request with visibility summary and Accept/Decline',
      (tester) async {
    when(() => repo.listLinks()).thenAnswer((_) async => [pendingFromDoctor]);
    when(() => repo.accept('l-1')).thenAnswer(
      (_) async => CareLinkItem(
        linkId: 'l-1',
        patientId: 'p-1',
        memberId: 'd-1',
        patientName: 'Anna Patient',
        memberName: 'Dr. Lee',
        requesterRole: UserRole.doctor,
        status: CareLinkStatus.active,
        requestedAt: DateTime.utc(2026, 12, 8, 10),
        respondedAt: DateTime.utc(2026, 12, 8, 11),
        visibilitySummary: const ['Text notes'],
      ),
    );

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          careLinkRepositoryProvider.overrideWithValue(repo),
          authControllerProvider.overrideWith(
            () => _StaticAuthController(
              const AuthState(
                session: AuthenticatedSession(
                  userId: 'p-1',
                  role: UserRole.patient,
                  name: 'Anna Patient',
                ),
                profile: UserProfile(
                  userId: 'p-1',
                  name: 'Anna Patient',
                  email: 'anna@example.com',
                  role: UserRole.patient,
                ),
              ),
            ),
          ),
        ],
        child: MaterialApp(theme: AppTheme.light(), home: const CareLinksScreen()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Dr. Lee'), findsOneWidget);
    expect(find.text('• Text notes'), findsOneWidget);
    expect(find.text('Accept'), findsOneWidget);
    expect(find.text('Decline'), findsOneWidget);
    expect(find.text('Link to a patient'), findsNothing);

    await tester.tap(find.text('Accept'));
    await tester.pumpAndSettle();
    expect(find.text('Active links'), findsOneWidget);
  });

  testWidgets('Offline failure renders ErrorState with Retry button', (tester) async {
    when(() => repo.listLinks()).thenThrow(const OfflineFailure());

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          careLinkRepositoryProvider.overrideWithValue(repo),
          authControllerProvider.overrideWith(
            () => _StaticAuthController(
              const AuthState(
                session: AuthenticatedSession(
                  userId: 'd-1',
                  role: UserRole.doctor,
                  name: 'Dr. Lee',
                ),
              ),
            ),
          ),
        ],
        child: MaterialApp(theme: AppTheme.light(), home: const CareLinksScreen()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('No internet connection'), findsOneWidget);
    expect(find.text('Retry'), findsOneWidget);
  });
}
