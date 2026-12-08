import 'package:cupertino_ui/cupertino_ui.dart';
import 'package:flutter_localizations/flutter_localizations.dart'
    show GlobalWidgetsLocalizations;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/theme/app_theme.dart';
import 'package:memora/features/m1_auth/presentation/auth_controller.dart';

/// Root application widget that configures themes, localization, and auth-aware routing.
class MemoraApp extends ConsumerStatefulWidget {
  const new({super.key});

  @override
  ConsumerState<MemoraApp> createState() => _MemoraAppState();
}

class _MemoraAppState extends ConsumerState<MemoraApp> {
  // Cached router instance so widget rebuilds do not recreate navigation history.
  GoRouter? _router;

  @override
  void dispose() {
    _router?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    // Watch the auth session listenable so GoRouter automatically re-runs its
    // redirect guards whenever the user logs in, verifies email, or logs out.
    final sessionListenable = ref.watch(sessionListenableProvider);
    // Lazily create a single GoRouter instance across widget rebuilds.
    _router ??= createAppRouter(sessionListenable: sessionListenable);

    return MaterialApp.router(
      title: 'Memora',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light(),
      darkTheme: AppTheme.dark(),
      routerConfig: _router,
      supportedLocales: const [Locale('en')],
      localizationsDelegates: const [
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
    );
  }
}
