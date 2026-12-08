import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/graphics/illustration.dart';
import 'package:memora/core/layout/window_class.dart';
import 'package:memora/core/theme/app_theme.dart';
import 'package:memora/core/widgets/app_button.dart';
import 'package:memora/core/widgets/status_chip.dart';
import 'package:memora/features/gallery/gallery_screen.dart';

Widget _wrap(Widget child, {ThemeData? theme, double textScale = 1.0}) {
  return MaterialApp(
    theme: theme ?? AppTheme.light(),
    home: MediaQuery(
      data: MediaQueryData(textScaler: TextScaler.linear(textScale)),
      child: child,
    ),
  );
}

void main() {
  testWidgets('AppButton and AppIconButton meet >= 48 dp touch targets', (tester) async {
    var tapped = false;
    await tester.pumpWidget(
      _wrap(
        Scaffold(
          body: Column(
            children: [
              AppButton(label: 'Save', onPressed: () => tapped = true),
              AppIconButton(
                icon: AppIconName.mic,
                semanticLabel: 'Record voice',
                onPressed: () {},
              ),
            ],
          ),
        ),
      ),
    );

    final buttonSize = tester.getSize(find.byType(AppButton));
    expect(buttonSize.height, greaterThanOrEqualTo(56));

    final iconSize = tester.getSize(find.byType(AppIconButton));
    expect(iconSize.width, greaterThanOrEqualTo(48));
    expect(iconSize.height, greaterThanOrEqualTo(48));

    await tester.tap(find.text('Save'));
    expect(tapped, isTrue);
  });

  testWidgets('StatusChip shows Retry only when Failed', (tester) async {
    var retried = false;
    await tester.pumpWidget(
      _wrap(
        Scaffold(
          body: Column(
            children: [
              const StatusChip(status: MemoryProcessingStatus.ready),
              StatusChip(
                status: MemoryProcessingStatus.failed,
                onRetry: () => retried = true,
              ),
            ],
          ),
        ),
      ),
    );

    expect(find.text('Ready'), findsOneWidget);
    expect(find.text('Failed'), findsOneWidget);
    expect(find.text('Retry'), findsOneWidget);
    await tester.tap(find.text('Retry'));
    expect(retried, isTrue);
  });

  testWidgets('AdaptiveScaffold renders NavigationBar on compact and NavigationRail on expanded',
      (tester) async {
    const destinations = [
      AdaptiveDestination(label: 'Home', icon: AppIconName.home),
      AdaptiveDestination(label: 'Profile', icon: AppIconName.user),
    ];

    // Compact (360 dp)
    tester.view.physicalSize = const Size(360, 800);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.reset);

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.light(),
        home: AdaptiveScaffold(
          destinations: destinations,
          selectedIndex: 0,
          onSelected: (_) {},
          body: const Text('Body'),
        ),
      ),
    );
    expect(find.byType(NavigationBar), findsOneWidget);
    expect(find.byType(NavigationRail), findsNothing);

    // Expanded (960 dp)
    tester.view.physicalSize = const Size(960, 800);
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.light(),
        home: AdaptiveScaffold(
          destinations: destinations,
          selectedIndex: 0,
          onSelected: (_) {},
          body: const Text('Body'),
        ),
      ),
    );
    expect(find.byType(NavigationRail), findsOneWidget);
    expect(find.byType(NavigationBar), findsNothing);
  });

  testWidgets('GalleryScreen renders all icons and illustrations in light, dark, and 2.0x font scale',
      (tester) async {
    tester.view.physicalSize = const Size(412, 915);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.reset);

    await tester.pumpWidget(_wrap(const GalleryScreen(), textScale: 2));
    await tester.pumpAndSettle();

    expect(find.text('Design Gallery'), findsOneWidget);
    expect(find.text('Icons (${AppIconName.values.length})'), findsOneWidget);
    expect(find.byType(BrandMark), findsNWidgets(2));

    // Toggle dark preview
    await tester.tap(find.text('Dark'));
    await tester.pumpAndSettle();
    expect(find.text('Light'), findsOneWidget);

    // Scroll to illustrations section
    await tester.scrollUntilVisible(
      find.text('Illustrations (${IllustrationName.values.length})'),
      400,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.text('Illustrations (${IllustrationName.values.length})'), findsOneWidget);
  });
}
