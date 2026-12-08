import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/features/m1_auth/domain/auth_models.dart';
import 'package:memora/features/m1_auth/presentation/auth_controller.dart';
import 'package:mocktail/mocktail.dart';

class _MockAuthRepository extends Mock implements AuthRepository;

void main() {
  late _MockAuthRepository repo;
  late ProviderContainer container;

  const sampleProfile = UserProfile(
    userId: 'u-1',
    name: 'Anna Smith',
    email: 'anna@example.com',
    role: UserRole.patient,
  );

  setUp(() {
    repo = _MockAuthRepository();
    container = ProviderContainer(
      overrides: [authRepositoryProvider.overrideWithValue(repo)],
    );
  });

  tearDown(() => container.dispose());

  test('login transitions to AuthenticatedSession on success', () async {
    when(() => repo.login(email: 'anna@example.com', password: 'StrongPassword!9'))
        .thenAnswer((_) async => sampleProfile);

    final ok = await container
        .read(authControllerProvider.notifier)
        .login(email: 'anna@example.com', password: 'StrongPassword!9');

    expect(ok, isTrue);
    final state = container.read(authControllerProvider);
    expect(state.session, isA<AuthenticatedSession>());
    expect(state.profile?.name, 'Anna Smith');
  });

  test('unverified login transitions to UnverifiedSession', () async {
    when(() => repo.login(email: 'anna@example.com', password: 'StrongPassword!9'))
        .thenThrow(const EmailNotVerifiedFailure());

    final ok = await container
        .read(authControllerProvider.notifier)
        .login(email: 'anna@example.com', password: 'StrongPassword!9');

    expect(ok, isFalse);
    final state = container.read(authControllerProvider);
    expect(state.session, isA<UnverifiedSession>());
  });

  test('register transitions to UnverifiedSession with confirmation message', () async {
    when(
      () => repo.register(
        name: 'Anna',
        email: 'anna@example.com',
        password: 'StrongPassword!9',
        role: UserRole.patient,
        privacyNoticeAccepted: true,
      ),
    ).thenAnswer((_) async => sampleProfile);

    final ok = await container.read(authControllerProvider.notifier).register(
          name: 'Anna',
          email: 'anna@example.com',
          password: 'StrongPassword!9',
          role: UserRole.patient,
          privacyNoticeAccepted: true,
        );

    expect(ok, isTrue);
    expect(container.read(authControllerProvider).session, isA<UnverifiedSession>());
  });

  test('logout and deleteAccount reset session to UnauthenticatedSession', () async {
    when(() => repo.login(email: 'anna@example.com', password: 'StrongPassword!9'))
        .thenAnswer((_) async => sampleProfile);
    when(() => repo.logout()).thenAnswer((_) async {});
    when(() => repo.deleteAccount()).thenAnswer((_) async {});

    final notifier = container.read(authControllerProvider.notifier);
    await notifier.login(email: 'anna@example.com', password: 'StrongPassword!9');
    await notifier.logout();
    expect(container.read(authControllerProvider).session, isA<UnauthenticatedSession>());

    await notifier.login(email: 'anna@example.com', password: 'StrongPassword!9');
    final deleted = await notifier.deleteAccount();
    expect(deleted, isTrue);
    expect(container.read(authControllerProvider).session, isA<UnauthenticatedSession>());
  });
}
