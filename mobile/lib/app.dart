import 'package:cupertino_ui/cupertino_ui.dart';
import 'package:flutter_localizations/flutter_localizations.dart'
    show GlobalWidgetsLocalizations;
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/theme/app_theme.dart';

class MemoraApp extends StatefulWidget {
  const new({super.key, this.sessionNotifier});

  final ValueNotifier<AuthSession>? sessionNotifier;

  @override
  State<MemoraApp> createState() => _MemoraAppState();
}

class _MemoraAppState extends State<MemoraApp> {
  late final ValueNotifier<AuthSession> _session =
      widget.sessionNotifier ?? ValueNotifier<AuthSession>(const UnauthenticatedSession());
  late final GoRouter _router = createAppRouter(sessionListenable: _session);

  @override
  void dispose() {
    _router.dispose();
    if (widget.sessionNotifier == null) {
      _session.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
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
