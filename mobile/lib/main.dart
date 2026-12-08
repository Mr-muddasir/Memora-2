import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/app.dart';

/// Entry point for the Memora mobile app, initializing Flutter bindings and Riverpod.
void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const ProviderScope(child: MemoraApp()));
}
