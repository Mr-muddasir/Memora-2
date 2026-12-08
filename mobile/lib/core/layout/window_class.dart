import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/graphics/illustration.dart';
import 'package:memora/core/theme/tokens.dart';

/// Window size classes from DESIGN.md §5.1 (based on window width, never device name).
enum WindowClass { compact, medium, expanded }

/// Computes the [WindowClass] breakpoint for the current screen width.
WindowClass windowClassOf(BuildContext context) {
  final width = MediaQuery.sizeOf(context).width;
  if (width < 600) return WindowClass.compact;
  if (width < 840) return WindowClass.medium;
  return WindowClass.expanded;
}

/// Returns standard horizontal page padding for the given [WindowClass].
double horizontalPaddingFor(WindowClass windowClass) {
  return switch (windowClass) {
    WindowClass.compact => MemoraSpacing.lg,
    WindowClass.medium => MemoraSpacing.xxl,
    WindowClass.expanded => 40,
  };
}

/// Centres content and caps its width so paragraphs stay readable (DESIGN.md §5.4).
class ContentWidth extends StatelessWidget {
  const new({
    required this.child,
    super.key,
    this.maxWidth = MemoraSpacing.maxParagraphWidth,
  });

  final Widget child;
  final double maxWidth;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: ConstrainedBox(
        constraints: BoxConstraints(maxWidth: maxWidth),
        child: child,
      ),
    );
  }
}

/// List + detail layout: side-by-side on expanded windows, single pane otherwise.
class TwoPane extends StatelessWidget {
  const new({
    required this.primary,
    required this.secondary,
    super.key,
    this.primaryWidth = 380,
  });

  final Widget primary;
  final Widget? secondary;
  final double primaryWidth;

  @override
  Widget build(BuildContext context) {
    if (windowClassOf(context) != WindowClass.expanded || secondary == null) {
      return primary;
    }
    return Row(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SizedBox(width: primaryWidth, child: primary),
        VerticalDivider(width: 1, color: context.colors.surfaceAlt),
        Expanded(child: secondary!),
      ],
    );
  }
}

/// Navigation destination metadata consumed by [AdaptiveScaffold].
class AdaptiveDestination {
  const new({
    required this.label,
    required this.icon,
  });

  final String label;
  final AppIconName icon;
}

/// Switches between bottom navigation bar (compact) and navigation rail (medium/expanded).
class AdaptiveScaffold extends StatelessWidget {
  const new({
    required this.destinations,
    required this.selectedIndex,
    required this.onSelected,
    required this.body,
    super.key,
    this.roleStripColor,
    this.appBar,
    this.floatingActionButton,
  });

  final List<AdaptiveDestination> destinations;
  final int selectedIndex;
  final ValueChanged<int> onSelected;
  final Widget body;
  final Color? roleStripColor;
  final PreferredSizeWidget? appBar;
  final Widget? floatingActionButton;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final wClass = windowClassOf(context);
    final wrappedBody = Column(
      children: [
        if (roleStripColor != null) Container(height: 6, color: roleStripColor),
        Expanded(child: body),
      ],
    );

    if (wClass == WindowClass.compact) {
      return Scaffold(
        appBar: appBar,
        body: wrappedBody,
        floatingActionButton: floatingActionButton,
        bottomNavigationBar: NavigationBar(
          height: 72,
          backgroundColor: c.surface,
          indicatorColor: c.primarySoft,
          selectedIndex: selectedIndex,
          onDestinationSelected: onSelected,
          destinations: [
            for (final d in destinations)
              NavigationDestination(
                icon: AppIcon(d.icon, size: 28, color: c.inkSoft),
                selectedIcon: AppIcon(d.icon, size: 28, color: c.primary),
                label: d.label,
              ),
          ],
        ),
      );
    }

    return Scaffold(
      appBar: appBar,
      floatingActionButton: floatingActionButton,
      body: Row(
        children: [
          NavigationRail(
            extended: wClass == WindowClass.expanded,
            minWidth: 88,
            minExtendedWidth: 168,
            backgroundColor: c.surface,
            indicatorColor: c.primarySoft,
            selectedIndex: selectedIndex,
            onDestinationSelected: onSelected,
            leading: const Padding(
              padding: EdgeInsets.symmetric(vertical: MemoraSpacing.md),
              child: BrandMark(size: 36),
            ),
            destinations: [
              for (final d in destinations)
                NavigationRailDestination(
                  icon: AppIcon(d.icon, size: 28, color: c.inkSoft),
                  selectedIcon: AppIcon(d.icon, size: 28, color: c.primary),
                  label: Text(d.label),
                ),
            ],
          ),
          VerticalDivider(width: 1, color: c.surfaceAlt),
          Expanded(child: wrappedBody),
        ],
      ),
    );
  }
}
