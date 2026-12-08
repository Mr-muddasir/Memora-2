import 'package:flutter_test/flutter_test.dart';
import 'package:memora/core/routing/app_router.dart';

void main() {
  group('Role-based router redirect guard (PRD §11.1, FR-M1-11/18)', () {
    test('unauthenticated user is redirected to login from every protected route', () {
      const session = UnauthenticatedSession();
      expect(resolveRouteRedirect(session: session, location: AppRoutes.login), isNull);
      expect(
        resolveRouteRedirect(session: session, location: AppRoutes.patientHome),
        AppRoutes.login,
      );
      expect(
        resolveRouteRedirect(session: session, location: AppRoutes.doctorHome),
        AppRoutes.login,
      );
      expect(
        resolveRouteRedirect(session: session, location: AppRoutes.caretakerHome),
        AppRoutes.login,
      );
    });

    test('unverified user is locked to verify-email screen', () {
      const session = UnverifiedSession(email: 'anna@example.com');
      expect(resolveRouteRedirect(session: session, location: AppRoutes.verifyEmail), isNull);
      expect(
        resolveRouteRedirect(session: session, location: AppRoutes.patientHome),
        AppRoutes.verifyEmail,
      );
    });

    test('authenticated role can only access its own route subtree', () {
      for (final role in UserRole.values) {
        final session = AuthenticatedSession(userId: 'u1', role: role, name: 'Test');
        final ownHome = AppRoutes.homeFor(role);
        expect(resolveRouteRedirect(session: session, location: ownHome), isNull);
        expect(resolveRouteRedirect(session: session, location: '$ownHome/details'), isNull);

        for (final otherRole in UserRole.values.where((r) => r != role)) {
          final otherRoute = AppRoutes.homeFor(otherRole);
          expect(
            resolveRouteRedirect(session: session, location: otherRoute),
            ownHome,
            reason: '$role must not reach $otherRoute',
          );
        }
      }
    });

    test('gallery route is allowed only in debug builds', () {
      const session = UnauthenticatedSession();
      expect(
        resolveRouteRedirect(
          session: session,
          location: AppRoutes.gallery,
        ),
        isNull,
      );
      expect(
        resolveRouteRedirect(
          session: session,
          location: AppRoutes.gallery,
          allowDebugGallery: false,
        ),
        AppRoutes.login,
      );
    });
  });
}
