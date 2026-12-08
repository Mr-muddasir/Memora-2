import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/app.dart';

/// Entry point for the Memora mobile app.
///
/// Initializes Flutter's engine bindings first (needed before async/plugin calls
/// like secure storage or audio) and wraps the root widget in Riverpod's
/// [ProviderScope] so all controllers and services can share dependency state.
void main() {
  // Ensure platform channels and widget bindings are ready before running the app.
  WidgetsFlutterBinding.ensureInitialized();
  // ProviderScope stores all Riverpod providers for the entire widget tree.
  runApp(const ProviderScope(child: MemoraApp()));
}
