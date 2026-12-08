import 'package:cupertino_ui/cupertino_ui.dart';
import 'package:flutter_localizations/flutter_localizations.dart'
    show GlobalWidgetsLocalizations;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/theme/app_theme.dart';
import 'package:memora/features/m1_auth/presentation/auth_controller.dart';

/// Root application widget configuring theme, localization, and auth-aware GoRouter.
class MemoraApp extends ConsumerStatefulWidget {
  const new({super.key});

  @override
  ConsumerState<MemoraApp> createState() => _MemoraAppState();
}

class _MemoraAppState extends ConsumerState<MemoraApp> {
  GoRouter? _router;

  @override
  void dispose() {
    _router?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final sessionListenable = ref.watch(sessionListenableProvider);
    // Keep one GoRouter instance across widget rebuilds; auth changes notify it via sessionListenable.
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
