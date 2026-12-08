import 'dart:async';
import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/device/audio_services.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/theme/app_theme.dart';
import 'package:memora/core/widgets/status_chip.dart';
import 'package:memora/core/widgets/voice_input_sheet.dart';
import 'package:memora/features/m3_memories/domain/memory_models.dart';
import 'package:memora/features/m3_memories/presentation/memories_controller.dart';
import 'package:memora/features/m3_memories/presentation/voice_recorder_screen.dart';
import 'package:memora/features/m5_search/domain/search_models.dart';
import 'package:memora/features/m5_search/presentation/search_controller.dart';
import 'package:memora/features/m5_search/presentation/search_results_screen.dart';
import 'package:mocktail/mocktail.dart';

class _FakeRecorder implements AudioRecorderService {
  new({this.permitted = true});

  final bool permitted;
  final _levels = StreamController<double>.broadcast();
  bool started = false;
  bool stopped = false;
  bool cancelled = false;

  @override
  Future<bool> hasPermission() async => permitted;

  @override
  Future<void> startRecording() async {
    started = true;
  }

  @override
  Future<RecordedClip?> stopRecording() async {
    stopped = true;
    return RecordedClip(
      bytes: Uint8List.fromList([1, 2, 3, 4]),
      fileName: 'rec.m4a',
      durationSeconds: 3.5,
    );
  }

  @override
  Future<void> cancelRecording() async {
    cancelled = true;
  }

  @override
  Stream<double> get levelStream => _levels.stream;

  @override
  Future<void> dispose() async {
    await _levels.close();
  }
}

class _FakePlayer implements AudioPlayerService {
  final _playing = StreamController<bool>.broadcast();
  bool played = false;
  bool stopped = false;

  @override
  Stream<bool> get isPlayingStream => _playing.stream;

  @override
  Future<void> playBytes(Uint8List bytes, {String extension = 'm4a'}) async {
    played = true;
    _playing.add(true);
  }

  @override
  Future<void> stop() async {
    stopped = true;
    _playing.add(false);
  }

  @override
  Future<void> dispose() async {
    await _playing.close();
  }
}

class _MockMemoryRepository extends Mock implements MemoryRepository;

class _MockSearchRepository extends Mock implements SearchRepository;

void main() {
  setUpAll(() {
    registerFallbackValue(
      RecordedClip(
        bytes: Uint8List(0),
        fileName: 'fallback.m4a',
        durationSeconds: 1,
      ),
    );
  });

  group('VoiceNoteRecorderScreen (S-08)', () {
    testWidgets('shows permission denied guidance when mic permission is denied',
        (tester) async {
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            audioRecorderFactoryProvider.overrideWithValue(
              () => _FakeRecorder(permitted: false),
            ),
            audioPlayerFactoryProvider.overrideWithValue(_FakePlayer.new),
          ],
          child: MaterialApp(
            theme: AppTheme.light(),
            home: const VoiceNoteRecorderScreen(),
          ),
        ),
      );

      expect(find.text('English only.'), findsOneWidget);
      await tester.tap(find.bySemanticsLabel('Start recording'));
      await tester.pumpAndSettle();

      expect(
        find.textContaining('Microphone permission was denied'),
        findsOneWidget,
      );
    });

    testWidgets('records, plays back, and saves a voice note', (tester) async {
      final memRepo = _MockMemoryRepository();
      final recorder = _FakeRecorder();
      final player = _FakePlayer();
      when(() => memRepo.createVoiceNote(any())).thenAnswer(
        (_) async => MemoryItem(
          memoryId: 'v-1',
          ownerId: 'p-1',
          authorId: 'p-1',
          authorName: 'Anna',
          authorRole: UserRole.patient,
          kind: MemoryKind.voiceNote,
          status: MemoryProcessingStatus.processing,
          preview: '',
          hasAudio: true,
          createdAt: DateTime.utc(2026, 12, 8),
          updatedAt: DateTime.utc(2026, 12, 8),
        ),
      );

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            memoryRepositoryProvider.overrideWithValue(memRepo),
            audioRecorderFactoryProvider.overrideWithValue(() => recorder),
            audioPlayerFactoryProvider.overrideWithValue(() => player),
          ],
          child: MaterialApp(
            theme: AppTheme.light(),
            home: const VoiceNoteRecorderScreen(),
          ),
        ),
      );

      expect(find.bySemanticsLabel('Start recording'), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('voice_record_button')));
      await tester.pump();
      await tester.pump();
      expect(recorder.started, isTrue);
      expect(find.bySemanticsLabel('Stop recording'), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('voice_record_button')));
      await tester.pump();
      await tester.pump();
      expect(recorder.stopped, isTrue);
      await tester.pumpAndSettle();

      expect(find.text('Play recording'), findsOneWidget);
      await tester.tap(find.text('Play recording'));
      await tester.pump();
      expect(player.played, isTrue);

      await tester.tap(find.text('Save'));
      await tester.pumpAndSettle();
      verify(() => memRepo.createVoiceNote(any())).called(1);
    });
  });

  testWidgets('VoiceInputSheet shows English-only notice and editable recognized text',
      (tester) async {
    String? confirmedText;

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          audioRecorderFactoryProvider.overrideWithValue(_FakeRecorder.new),
        ],
        child: MaterialApp(
          theme: AppTheme.light(),
          home: Scaffold(
            body: Builder(
              builder: (context) => ElevatedButton(
                onPressed: () async {
                  confirmedText = await VoiceInputSheet.show(
                    context,
                    title: 'Speak your search',
                    onRecognize: (_) async => 'where are my reading glasses',
                  );
                },
                child: const Text('Open voice'),
              ),
            ),
          ),
        ),
      ),
    );

    await tester.tap(find.text('Open voice'));
    await tester.pumpAndSettle();
    expect(find.text('English only.'), findsOneWidget);

    await tester.tap(find.bySemanticsLabel('Start recording'));
    await tester.pump();
    await tester.tap(find.bySemanticsLabel('Stop recording'));
    await tester.pumpAndSettle();

    expect(find.text('where are my reading glasses'), findsOneWidget);
    await tester.enterText(find.byType(TextField), 'where are my keys');
    await tester.tap(find.text('Use this text'));
    await tester.pumpAndSettle();

    expect(confirmedText, 'where are my keys');
  });

  group('SearchResultsScreen (S-14)', () {
    testWidgets('renders semantic results with author and matching passage',
        (tester) async {
      final repo = _MockSearchRepository();
      when(() => repo.search('blood pressure')).thenAnswer(
        (_) async => SearchOutcome(
          kind: SearchResultKind.results,
          query: 'blood pressure',
          items: [
            RankedMemoryHit(
              memoryId: 'm-1',
              kind: MemoryKind.careNote,
              createdAt: DateTime.utc(2026, 12, 8, 9),
              score: 0.88,
              matchingPassage:
                  'Check blood pressure every morning before breakfast.',
              passagePosition: 0,
              authorName: 'Dr. Lee',
              authorRole: UserRole.doctor,
            ),
          ],
        ),
      );

      await tester.pumpWidget(
        ProviderScope(
          overrides: [searchRepositoryProvider.overrideWithValue(repo)],
          child: MaterialApp(
            theme: AppTheme.light(),
            home: const SearchResultsScreen(initialQuery: 'blood pressure'),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(
        find.text('Check blood pressure every morning before breakfast.'),
        findsOneWidget,
      );
      expect(find.text('Saved by Dr. Lee (Doctor)'), findsOneWidget);
    });

    testWidgets('renders item_not_found with fallback results and item_answer',
        (tester) async {
      final repo = _MockSearchRepository();
      when(() => repo.search('Where are my keys?')).thenAnswer(
        (_) async => SearchOutcome(
          kind: SearchResultKind.itemAnswer,
          query: 'Where are my keys?',
          itemName: 'keys',
          statement:
              'Last seen in a photo taken on 2026-12-08 10:30 UTC. The item may have moved.',
          latestSighting: ItemSighting(
            itemId: 'i-1',
            memoryId: 'p-1',
            itemName: 'keys',
            itemKey: 'key',
            placeLabel: 'kitchen shelf',
            sightedAt: DateTime.utc(2026, 12, 8, 10, 30),
            origin: 'detected',
            confidence: 0.94,
          ),
          earlierSightings: [
            ItemSighting(
              itemId: 'i-0',
              memoryId: 'p-0',
              itemName: 'keys',
              itemKey: 'key',
              placeLabel: 'hallway table',
              sightedAt: DateTime.utc(2026, 12, 7, 9),
              origin: 'detected',
            ),
          ],
        ),
      );

      await tester.pumpWidget(
        ProviderScope(
          overrides: [searchRepositoryProvider.overrideWithValue(repo)],
          child: MaterialApp(
            theme: AppTheme.light(),
            home: const SearchResultsScreen(initialQuery: 'Where are my keys?'),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('kitchen shelf'), findsOneWidget);
      expect(find.textContaining('The item may have moved.'), findsOneWidget);
      expect(find.text('Earlier sightings'), findsOneWidget);
      expect(find.text('hallway table'), findsOneWidget);
    });

    testWidgets('renders empty state and offline error state', (tester) async {
      final repo = _MockSearchRepository();
      when(() => repo.search('nothing')).thenAnswer(
        (_) async => const SearchOutcome(
          kind: SearchResultKind.empty,
          query: 'nothing',
          message: 'No matching memories found.',
        ),
      );
      when(() => repo.search('offline')).thenThrow(const OfflineFailure());

      await tester.pumpWidget(
        ProviderScope(
          overrides: [searchRepositoryProvider.overrideWithValue(repo)],
          child: MaterialApp(
            theme: AppTheme.light(),
            home: const SearchResultsScreen(initialQuery: 'nothing'),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('No matching memories found.'), findsWidgets);

      await tester.pumpWidget(
        ProviderScope(
          overrides: [searchRepositoryProvider.overrideWithValue(repo)],
          child: MaterialApp(
            theme: AppTheme.light(),
            home: const SearchResultsScreen(
              key: ValueKey('offline'),
              initialQuery: 'offline',
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('No internet connection'), findsOneWidget);
      expect(find.text('Retry'), findsOneWidget);
    });
  });
}
