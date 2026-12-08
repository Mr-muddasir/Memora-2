import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/theme/app_theme.dart';
import 'package:memora/features/m1_auth/presentation/login_screen.dart';
import 'package:memora/features/m1_auth/presentation/profile_and_about_screens.dart';
import 'package:memora/features/m1_auth/presentation/register_screen.dart';

Widget _app(Widget home, {double textScale = 1.0}) {
  return ProviderScope(
    child: MaterialApp(
      theme: AppTheme.light(),
      home: MediaQuery(
        data: MediaQueryData(textScaler: TextScaler.linear(textScale)),
        child: home,
      ),
    ),
  );
}

void main() {
  testWidgets('LoginScreen validates empty fields and renders cleanly at 2.0x font scale',
      (tester) async {
    tester.view.physicalSize = const Size(412, 915);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);

    await tester.pumpWidget(_app(const LoginScreen(), textScale: 2));
    await tester.pumpAndSettle();

    expect(find.text('Memora'), findsOneWidget);
    await tester.ensureVisible(find.text('Log in'));
    await tester.tap(find.text('Log in'));
    await tester.pump();

    expect(find.text('Enter a valid email address.'), findsOneWidget);
    expect(find.text('Enter your password.'), findsOneWidget);
  });

  testWidgets('RegisterScreen shows mandatory privacy notice (FR-M1-17) and role options',
      (tester) async {
    await tester.pumpWidget(_app(const RegisterScreen()));
    await tester.pumpAndSettle();

    expect(find.text('Patient'), findsOneWidget);
    expect(find.text('Doctor'), findsOneWidget);
    expect(find.text('Caretaker'), findsOneWidget);
    expect(
      find.textContaining("Doctors and caretakers can see a patient's data only after the patient accepts a link."),
      findsOneWidget,
    );
  });

  testWidgets('AboutScreen displays verbatim medical disclaimer (PRD §21)', (tester) async {
    await tester.pumpWidget(_app(const AboutScreen()));
    await tester.pumpAndSettle();

    expect(
      find.textContaining('Memora does not diagnose or treat any medical condition and gives no medical advice.'),
      findsOneWidget,
    );
  });
}
