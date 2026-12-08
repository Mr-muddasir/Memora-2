import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/features/m1_auth/presentation/auth_controller.dart';
import 'package:memora/features/m5_search/data/search_api_repository.dart';
import 'package:memora/features/m5_search/domain/search_models.dart';

/// Riverpod provider for [SearchRepository].
final searchRepositoryProvider = Provider<SearchRepository>((ref) {
  return SearchApiRepository(dio: ref.watch(apiClientProvider));
});

/// Immutable UI state for search: current [query], [loading] flag, [outcome], and [error].
class SearchState {
  const new({
    this.query = '',
    this.loading = false,
    this.outcome,
    this.error,
  });

  final String query;
  final bool loading;
  final SearchOutcome? outcome;
  final AppFailure? error;

  SearchState copyWith({
    String? query,
    bool? loading,
    SearchOutcome? outcome,
    AppFailure? error,
    bool clearError = false,
    bool clearOutcome = false,
  }) {
    return SearchState(
      query: query ?? this.query,
      loading: loading ?? this.loading,
      outcome: clearOutcome ? null : (outcome ?? this.outcome),
      error: clearError ? null : (error ?? this.error),
    );
  }
}

/// Riverpod controller driving text and voice search execution.
final searchControllerProvider =
    NotifierProvider<SearchController, SearchState>(SearchController.new);

/// Coordinates voice/text search queries for both item-location answers and ranked memories.
class SearchController extends Notifier<SearchState> {
  @override
  SearchState build() => const SearchState();

  SearchRepository get _repo => ref.read(searchRepositoryProvider);

  /// Submits [queryText] to the search endpoint and stores the resulting [SearchOutcome].
  Future<void> runSearch(String queryText) async {
    final trimmed = queryText.trim();
    if (trimmed.isEmpty) return;
    state = SearchState(query: trimmed, loading: true);
    try {
      final outcome = await _repo.search(trimmed);
      state = SearchState(query: trimmed, outcome: outcome);
    } on AppFailure catch (failure) {
      state = SearchState(query: trimmed, error: failure);
    }
  }
}
