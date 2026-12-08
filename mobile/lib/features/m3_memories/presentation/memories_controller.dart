import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:memora/core/device/audio_services.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/widgets/status_chip.dart';
import 'package:memora/features/m1_auth/presentation/auth_controller.dart';
import 'package:memora/features/m3_memories/data/memory_api_repository.dart';
import 'package:memora/features/m3_memories/domain/memory_models.dart';

/// Riverpod provider for [MemoryRepository].
final memoryRepositoryProvider = Provider<MemoryRepository>((ref) {
  return MemoryApiRepository(dio: ref.watch(apiClientProvider));
});

/// Riverpod provider for [TxtFilePickerService].
final txtFilePickerProvider = Provider<TxtFilePickerService>((ref) {
  return const DeviceTxtFilePickerService();
});

/// Immutable UI state for the patient's paginated memories timeline and active filters.
class MemoriesListState {
  const new({
    this.items = const [],
    this.filter = const MemoryFilter(),
    this.nextCursor,
    this.loading = false,
    this.loadingMore = false,
    this.busy = false,
    this.error,
  });

  final List<MemoryItem> items;
  final MemoryFilter filter;
  final String? nextCursor;
  final bool loading;
  final bool loadingMore;
  final bool busy;
  final AppFailure? error;

  bool get hasMore => nextCursor != null;

  /// True while any memory is still being transcribed/indexed in the background.
  bool get hasProcessing =>
      items.any((m) => m.status == MemoryProcessingStatus.processing);

  MemoriesListState copyWith({
    List<MemoryItem>? items,
    MemoryFilter? filter,
    String? nextCursor,
    bool? loading,
    bool? loadingMore,
    bool? busy,
    AppFailure? error,
    bool clearCursor = false,
    bool clearError = false,
  }) {
    return MemoriesListState(
      items: items ?? this.items,
      filter: filter ?? this.filter,
      nextCursor: clearCursor ? null : (nextCursor ?? this.nextCursor),
      loading: loading ?? this.loading,
      loadingMore: loadingMore ?? this.loadingMore,
      busy: busy ?? this.busy,
      error: clearError ? null : (error ?? this.error),
    );
  }
}

/// Riverpod controller managing the patient's memories list, filters, and CRUD actions.
final patientMemoriesControllerProvider =
    NotifierProvider<PatientMemoriesController, MemoriesListState>(
  PatientMemoriesController.new,
);

/// Notifier driving memory listing, cursor pagination, filtering, creation, and polling.
class PatientMemoriesController extends Notifier<MemoriesListState> {
  @override
  MemoriesListState build() => const MemoriesListState();

  MemoryRepository get _repo => ref.read(memoryRepositoryProvider);

  String? get _currentPatientId {
    final session = ref.read(authControllerProvider).session;
    return switch (session) {
      AuthenticatedSession(:final userId, role: UserRole.patient) => userId,
      _ => null,
    };
  }

  /// Loads the first page of memories for [patientId] (or the signed-in patient).
  Future<void> load({String? patientId}) async {
    final pid = patientId ?? _currentPatientId;
    if (pid == null) return;
    state = state.copyWith(loading: true, clearError: true, clearCursor: true);
    try {
      final page = await _repo.listPatientMemories(
        patientId: pid,
        filter: state.filter,
      );
      state = state.copyWith(
        loading: false,
        items: page.items,
        nextCursor: page.nextCursor,
        clearCursor: page.nextCursor == null,
      );
    } on AppFailure catch (failure) {
      state = state.copyWith(loading: false, error: failure);
    }
  }

  /// Appends the next cursor page of memories when available.
  Future<void> loadMore({String? patientId}) async {
    final pid = patientId ?? _currentPatientId;
    if (pid == null || !state.hasMore || state.loadingMore || state.loading) return;
    state = state.copyWith(loadingMore: true, clearError: true);
    try {
      final page = await _repo.listPatientMemories(
        patientId: pid,
        filter: state.filter,
        cursor: state.nextCursor,
      );
      state = state.copyWith(
        loadingMore: false,
        items: [...state.items, ...page.items],
        nextCursor: page.nextCursor,
        clearCursor: page.nextCursor == null,
      );
    } on AppFailure catch (failure) {
      state = state.copyWith(loadingMore: false, error: failure);
    }
  }

  /// Replaces `state.filter` and reloads the first page of memories.
  Future<void> applyFilter(MemoryFilter filter, {String? patientId}) async {
    state = state.copyWith(filter: filter, clearCursor: true);
    await load(patientId: patientId);
  }

  /// Resets all active filters and reloads the full timeline.
  Future<void> clearFilters({String? patientId}) async {
    state = state.copyWith(filter: const MemoryFilter(), clearCursor: true);
    await load(patientId: patientId);
  }

  /// Creates a text note and prepends it to the list.
  Future<MemoryItem?> createTextNote(String text) {
    return _createAndPrepend(() => _repo.createTextNote(text));
  }

  /// Uploads a voice recording and prepends the new memory (starts in `processing` status).
  Future<MemoryItem?> createVoiceNote(RecordedClip clip) {
    return _createAndPrepend(() => _repo.createVoiceNote(clip));
  }

  /// Saves pasted consultation transcript text and prepends it.
  Future<MemoryItem?> createTranscript({
    required String text,
    String? patientId,
  }) {
    return _createAndPrepend(
      () => _repo.createTranscript(text: text, patientId: patientId),
    );
  }

  /// Uploads a `.txt` consultation transcript file and prepends it.
  Future<MemoryItem?> createTranscriptFromTxt({
    required PickedTxtFile file,
    String? patientId,
  }) {
    return _createAndPrepend(
      () => _repo.createTranscriptFromTxt(file: file, patientId: patientId),
    );
  }

  /// Doctor creates a care note for a linked patient and prepends it.
  Future<MemoryItem?> createCareNote({
    required String patientId,
    required String text,
  }) {
    return _createAndPrepend(
      () => _repo.createCareNote(patientId: patientId, text: text),
    );
  }

  /// Updates an existing memory's text or transcript and refreshes its item in place.
  Future<MemoryItem?> updateMemory({
    required String memoryId,
    String? text,
    String? transcript,
  }) async {
    state = state.copyWith(busy: true, clearError: true);
    try {
      final updated = await _repo.updateMemory(
        memoryId: memoryId,
        text: text,
        transcript: transcript,
      );
      _replaceItem(updated);
      state = state.copyWith(busy: false);
      return updated;
    } on AppFailure catch (failure) {
      state = state.copyWith(busy: false, error: failure);
      return null;
    }
  }

  /// Re-queues a failed memory for server processing and updates it in the list.
  Future<MemoryItem?> retryMemory(String memoryId) async {
    state = state.copyWith(busy: true, clearError: true);
    try {
      final updated = await _repo.retryMemory(memoryId);
      _replaceItem(updated);
      state = state.copyWith(busy: false);
      return updated;
    } on AppFailure catch (failure) {
      state = state.copyWith(busy: false, error: failure);
      return null;
    }
  }

  /// Deletes a memory on the server and removes it from the local list.
  Future<bool> deleteMemory(String memoryId) async {
    state = state.copyWith(busy: true, clearError: true);
    try {
      await _repo.deleteMemory(memoryId);
      state = state.copyWith(
        busy: false,
        items: state.items.where((m) => m.memoryId != memoryId).toList(),
      );
      return true;
    } on AppFailure catch (failure) {
      state = state.copyWith(busy: false, error: failure);
      return false;
    }
  }

  /// Poll `GET /memories/{id}` for any items currently in `processing` (PRD §5.4).
  Future<void> refreshProcessingItems() async {
    final processing = state.items
        .where((m) => m.status == MemoryProcessingStatus.processing)
        .toList();
    for (final item in processing) {
      try {
        final fresh = await _repo.getMemory(item.memoryId);
        _replaceItem(fresh);
      } on AppFailure {
        // Ignore transient poll errors; next pull or backoff poll will retry.
      }
    }
  }

  /// Runs a creation call and prepends the new item if it matches the active filter.
  Future<MemoryItem?> _createAndPrepend(
    Future<MemoryItem> Function() createFn,
  ) async {
    state = state.copyWith(busy: true, clearError: true);
    try {
      final created = await createFn();
      if (!state.filter.isActive || state.filter.kind == created.kind) {
        state = state.copyWith(busy: false, items: [created, ...state.items]);
      } else {
        state = state.copyWith(busy: false);
      }
      return created;
    } on AppFailure catch (failure) {
      state = state.copyWith(busy: false, error: failure);
      return null;
    }
  }

  void _replaceItem(MemoryItem updated) {
    state = state.copyWith(
      items: [
        for (final item in state.items)
          if (item.memoryId == updated.memoryId) updated else item,
      ],
    );
  }
}
