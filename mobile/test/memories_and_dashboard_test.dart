import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/theme/app_theme.dart';
import 'package:memora/core/widgets/search_bar_with_mic.dart';
import 'package:memora/core/widgets/status_chip.dart';
import 'package:memora/features/m10_dashboard/presentation/patient_home_screen.dart';
import 'package:memora/features/m1_auth/presentation/auth_controller.dart';
import 'package:memora/features/m2_links/domain/care_link_models.dart';
import 'package:memora/features/m2_links/presentation/care_links_controller.dart';
import 'package:memora/features/m3_memories/domain/memory_models.dart';
import 'package:memora/features/m3_memories/presentation/memories_controller.dart';
import 'package:memora/features/m3_memories/presentation/memory_detail_screen.dart';
import 'package:memora/features/m3_memories/presentation/memory_editors.dart';
import 'package:mocktail/mocktail.dart';

class _MockMemoryRepository extends Mock implements MemoryRepository;

class _MockCareLinkRepository extends Mock implements CareLinkRepository;

class _MockTxtPicker extends Mock implements TxtFilePickerService;

class _StaticAuthController extends AuthController {
  new(this._initial);
  final AuthState _initial;
  @override
  AuthState build() => _initial;
}

MemoryItem _sampleMemory({
  String id = 'm-1',
  String ownerId = 'p-1',
  String authorId = 'p-1',
  String authorName = 'Anna Patient',
  UserRole authorRole = UserRole.patient,
  MemoryKind kind = MemoryKind.textNote,
  MemoryProcessingStatus status = MemoryProcessingStatus.ready,
  String text = 'Glasses are on the bedside table.',
}) {
  return MemoryItem(
    memoryId: id,
    ownerId: ownerId,
    authorId: authorId,
    authorName: authorName,
    authorRole: authorRole,
    kind: kind,
    status: status,
    preview: text,
    text: text,
    createdAt: DateTime.utc(2026, 12, 8, 9),
    updatedAt: DateTime.utc(2026, 12, 8, 9),
  );
}

void main() {
  setUpAll(() {
    registerFallbackValue(const MemoryFilter());
    registerFallbackValue(
      PickedTxtFile(name: 'fallback.txt', bytes: Uint8List(0)),
    );
  });

  group('MemoryItem edit/delete permissions (FR-M3-19..21, FR-M10-09)', () {
    test('enforces role and authorship rules on all memory types', () {
      final patientNote = _sampleMemory();
      final doctorCareNote = _sampleMemory(
        id: 'm-2',
        authorId: 'd-1',
        authorName: 'Dr. Lee',
        authorRole: UserRole.doctor,
        kind: MemoryKind.careNote,
      );

      // Patient edits & deletes own text note; deletes but does NOT edit doctor care note
      expect(patientNote.canEdit(actorId: 'p-1', actorRole: UserRole.patient), isTrue);
      expect(patientNote.canDelete(actorId: 'p-1', actorRole: UserRole.patient), isTrue);
      expect(doctorCareNote.canEdit(actorId: 'p-1', actorRole: UserRole.patient), isFalse);
      expect(doctorCareNote.canDelete(actorId: 'p-1', actorRole: UserRole.patient), isTrue);

      // Authoring doctor edits & deletes own care note; other doctor & caretaker cannot
      expect(doctorCareNote.canEdit(actorId: 'd-1', actorRole: UserRole.doctor), isTrue);
      expect(doctorCareNote.canDelete(actorId: 'd-1', actorRole: UserRole.doctor), isTrue);
      expect(doctorCareNote.canEdit(actorId: 'd-2', actorRole: UserRole.doctor), isFalse);
      expect(doctorCareNote.canDelete(actorId: 'd-2', actorRole: UserRole.doctor), isFalse);
      expect(doctorCareNote.canEdit(actorId: 'c-1', actorRole: UserRole.caretaker), isFalse);
      expect(doctorCareNote.canDelete(actorId: 'c-1', actorRole: UserRole.caretaker), isFalse);
    });
  });

  group('PatientMemoriesController', () {
    late _MockMemoryRepository repo;
    late ProviderContainer container;

    setUp(() {
      repo = _MockMemoryRepository();
      container = ProviderContainer(
        overrides: [
          memoryRepositoryProvider.overrideWithValue(repo),
          authControllerProvider.overrideWith(
            () => _StaticAuthController(
              const AuthState(
                session: AuthenticatedSession(
                  userId: 'p-1',
                  role: UserRole.patient,
                  name: 'Anna Patient',
                ),
              ),
            ),
          ),
        ],
      );
    });

    tearDown(() => container.dispose());

    test('supports cursor pagination, filters, clearFilters and processing poll', () async {
      when(
        () => repo.listPatientMemories(
          patientId: 'p-1',
          filter: any(named: 'filter'),
        ),
      ).thenAnswer(
        (_) async => MemoryPage(
          items: [
            _sampleMemory(status: MemoryProcessingStatus.processing),
          ],
          nextCursor: 'cur-1',
        ),
      );
      when(
        () => repo.listPatientMemories(
          patientId: 'p-1',
          filter: any(named: 'filter'),
          cursor: 'cur-1',
        ),
      ).thenAnswer(
        (_) async => MemoryPage(items: [_sampleMemory(id: 'm-2')]),
      );
      when(() => repo.getMemory('m-1')).thenAnswer(
        (_) async => _sampleMemory(),
      );

      final ctrl = container.read(patientMemoriesControllerProvider.notifier);
      await ctrl.load();
      expect(container.read(patientMemoriesControllerProvider).items.length, 1);
      expect(container.read(patientMemoriesControllerProvider).hasProcessing, isTrue);

      await ctrl.loadMore();
      expect(container.read(patientMemoriesControllerProvider).items.length, 2);
      expect(container.read(patientMemoriesControllerProvider).hasMore, isFalse);

      await ctrl.refreshProcessingItems();
      expect(container.read(patientMemoriesControllerProvider).hasProcessing, isFalse);

      await ctrl.applyFilter(const MemoryFilter(kind: MemoryKind.textNote));
      expect(container.read(patientMemoriesControllerProvider).filter.isActive, isTrue);

      await ctrl.clearFilters();
      expect(container.read(patientMemoriesControllerProvider).filter.isActive, isFalse);
    });
  });

  testWidgets('PatientHomeScreen (S-05) renders search first, cards, filters & 2.0x font scale',
      (tester) async {
    tester.view.physicalSize = const Size(412, 915);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);

    final memRepo = _MockMemoryRepository();
    final linkRepo = _MockCareLinkRepository();

    when(
      () => memRepo.listPatientMemories(
        patientId: 'p-1',
        filter: any(named: 'filter'),
        cursor: any(named: 'cursor'),
      ),
    ).thenAnswer(
      (_) async => MemoryPage(
        items: [
          _sampleMemory(),
          _sampleMemory(
            id: 'm-2',
            authorId: 'd-1',
            authorName: 'Dr. Lee',
            authorRole: UserRole.doctor,
            kind: MemoryKind.careNote,
            text: 'Walk 15 minutes after lunch.',
          ),
        ],
      ),
    );
    when(linkRepo.listLinks).thenAnswer(
      (_) async => [
        CareLinkItem(
          linkId: 'l-1',
          patientId: 'p-1',
          memberId: 'd-2',
          patientName: 'Anna',
          memberName: 'Dr. Smith',
          requesterRole: UserRole.doctor,
          status: CareLinkStatus.pending,
          requestedAt: DateTime.utc(2026, 12, 8),
          visibilitySummary: const ['Text notes'],
        ),
      ],
    );

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          memoryRepositoryProvider.overrideWithValue(memRepo),
          careLinkRepositoryProvider.overrideWithValue(linkRepo),
          authControllerProvider.overrideWith(
            () => _StaticAuthController(
              const AuthState(
                session: AuthenticatedSession(
                  userId: 'p-1',
                  role: UserRole.patient,
                  name: 'Anna Patient',
                ),
              ),
            ),
          ),
        ],
        child: MaterialApp(
          theme: AppTheme.light(),
          home: const MediaQuery(
            data: MediaQueryData(textScaler: TextScaler.linear(2)),
            child: PatientHomeScreen(),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Good day, Anna'), findsOneWidget);
    expect(find.byType(SearchBarWithMic), findsOneWidget);
    expect(find.textContaining('1 pending care link request'), findsOneWidget);

    // At 2.0x font scale the memory list sits below the fold -> scroll down lazily
    await tester.scrollUntilVisible(
      find.text('Glasses are on the bedside table.'),
      300,
      scrollable: find.byWidgetPredicate(
        (w) => w is Scrollable && w.axisDirection == AxisDirection.down,
      ).first,
    );
    expect(find.text('Glasses are on the bedside table.'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.textContaining('Dr. Lee (Doctor)'),
      200,
      scrollable: find.byWidgetPredicate(
        (w) => w is Scrollable && w.axisDirection == AxisDirection.down,
      ).first,
    );
    expect(find.textContaining('Dr. Lee (Doctor)'), findsOneWidget);
  });

  testWidgets('TextNoteEditorScreen (S-07) rejects blank text', (tester) async {
    final memRepo = _MockMemoryRepository();

    await tester.pumpWidget(
      ProviderScope(
        overrides: [memoryRepositoryProvider.overrideWithValue(memRepo)],
        child: MaterialApp(
          theme: AppTheme.light(),
          home: const TextNoteEditorScreen(),
        ),
      ),
    );
    await tester.tap(find.text('Save'));
    await tester.pump();
    expect(find.text('Enter some text before saving.'), findsOneWidget);
  });

  testWidgets('TranscriptEditorScreen (S-11) picks and uploads a .txt file', (tester) async {
    final memRepo = _MockMemoryRepository();
    final picker = _MockTxtPicker();

    when(picker.pickTxtFile).thenAnswer(
      (_) async => PickedTxtFile(
        name: 'visit.txt',
        bytes: Uint8List.fromList('Doctor note'.codeUnits),
      ),
    );
    when(
      () => memRepo.createTranscriptFromTxt(
        file: any(named: 'file'),
        patientId: any(named: 'patientId'),
      ),
    ).thenAnswer((_) async => _sampleMemory(kind: MemoryKind.consultationTranscript));

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          memoryRepositoryProvider.overrideWithValue(memRepo),
          txtFilePickerProvider.overrideWithValue(picker),
        ],
        child: MaterialApp(
          theme: AppTheme.light(),
          home: const TranscriptEditorScreen(),
        ),
      ),
    );

    await tester.tap(find.text('Choose a .txt file'));
    await tester.pumpAndSettle();
    expect(find.text('Selected: visit.txt'), findsOneWidget);

    await tester.tap(find.text('Save'));
    await tester.pumpAndSettle();
    verify(
      () => memRepo.createTranscriptFromTxt(
        file: any(named: 'file'),
      ),
    ).called(1);
  });

  testWidgets('MemoryDetailScreen (S-13) shows Retry on Failed and asks ConfirmDialog on Delete',
      (tester) async {
    final memRepo = _MockMemoryRepository();
    when(() => memRepo.getMemory('m-fail')).thenAnswer(
      (_) async => _sampleMemory(
        id: 'm-fail',
        status: MemoryProcessingStatus.failed,
      ),
    );
    when(() => memRepo.retryMemory('m-fail')).thenAnswer(
      (_) async => _sampleMemory(id: 'm-fail'),
    );
    when(() => memRepo.deleteMemory('m-fail')).thenAnswer((_) async {});

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          memoryRepositoryProvider.overrideWithValue(memRepo),
          authControllerProvider.overrideWith(
            () => _StaticAuthController(
              const AuthState(
                session: AuthenticatedSession(
                  userId: 'p-1',
                  role: UserRole.patient,
                  name: 'Anna',
                ),
              ),
            ),
          ),
        ],
        child: MaterialApp(
          theme: AppTheme.light(),
          home: const MemoryDetailScreen(memoryId: 'm-fail'),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Failed'), findsOneWidget);
    expect(find.text('Retry'), findsOneWidget);
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();
    expect(find.text('Ready'), findsOneWidget);

    // Delete asks for confirmation first (FR-M3-22)
    await tester.tap(find.text('Delete'));
    await tester.pumpAndSettle();
    expect(find.text('Delete this text note?'), findsOneWidget);
    await tester.tap(find.text('Delete').last);
    await tester.pumpAndSettle();
    verify(() => memRepo.deleteMemory('m-fail')).called(1);
  });

  testWidgets('PatientHomeScreen shows Offline ErrorState when offline', (tester) async {
    final memRepo = _MockMemoryRepository();
    final linkRepo = _MockCareLinkRepository();
    when(
      () => memRepo.listPatientMemories(
        patientId: 'p-1',
        filter: any(named: 'filter'),
        cursor: any(named: 'cursor'),
      ),
    ).thenThrow(const OfflineFailure());
    when(linkRepo.listLinks).thenAnswer((_) async => const []);

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          memoryRepositoryProvider.overrideWithValue(memRepo),
          careLinkRepositoryProvider.overrideWithValue(linkRepo),
          authControllerProvider.overrideWith(
            () => _StaticAuthController(
              const AuthState(
                session: AuthenticatedSession(
                  userId: 'p-1',
                  role: UserRole.patient,
                  name: 'Anna',
                ),
              ),
            ),
          ),
        ],
        child: MaterialApp(
          theme: AppTheme.light(),
          home: const PatientHomeScreen(),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('No internet connection'), findsOneWidget);
    expect(find.text('Retry'), findsOneWidget);
  });
}
