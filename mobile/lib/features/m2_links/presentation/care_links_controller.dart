import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/features/m1_auth/presentation/auth_controller.dart';
import 'package:memora/features/m2_links/data/care_link_api_repository.dart';
import 'package:memora/features/m2_links/domain/care_link_models.dart';

/// Riverpod provider for [CareLinkRepository].
final careLinkRepositoryProvider = Provider<CareLinkRepository>((ref) {
  return CareLinkApiRepository(dio: ref.watch(apiClientProvider));
});

/// Immutable UI state for the Care Links screen (links list, loading, and banners).
class CareLinksState {
  const new({
    this.links = const [],
    this.loading = false,
    this.busy = false,
    this.error,
    this.bannerMessage,
  });

  final List<CareLinkItem> links;
  final bool loading;
  final bool busy;
  final AppFailure? error;
  final String? bannerMessage;

  List<CareLinkItem> get pending =>
      links.where((l) => l.status == CareLinkStatus.pending).toList();
  List<CareLinkItem> get active =>
      links.where((l) => l.status == CareLinkStatus.active).toList();

  CareLinksState copyWith({
    List<CareLinkItem>? links,
    bool? loading,
    bool? busy,
    AppFailure? error,
    String? bannerMessage,
    bool clearError = false,
    bool clearBanner = false,
  }) {
    return CareLinksState(
      links: links ?? this.links,
      loading: loading ?? this.loading,
      busy: busy ?? this.busy,
      error: clearError ? null : (error ?? this.error),
      bannerMessage: clearBanner ? null : (bannerMessage ?? this.bannerMessage),
    );
  }
}

/// Riverpod controller managing care link loading and state transitions.
final careLinksControllerProvider =
    NotifierProvider<CareLinksController, CareLinksState>(CareLinksController.new);

/// Notifier driving care link list loading, requests, and accept/decline/end actions.
class CareLinksController extends Notifier<CareLinksState> {
  @override
  CareLinksState build() => const CareLinksState();

  CareLinkRepository get _repo => ref.read(careLinkRepositoryProvider);

  Future<void> load() async {
    state = state.copyWith(loading: true, clearError: true);
    try {
      final items = await _repo.listLinks();
      state = state.copyWith(loading: false, links: items);
    } on AppFailure catch (failure) {
      state = state.copyWith(loading: false, error: failure);
    }
  }

  Future<bool> sendRequest(String patientEmail) async {
    state = state.copyWith(busy: true, clearError: true, clearBanner: true);
    try {
      final msg = await _repo.sendRequest(patientEmail);
      final items = await _repo.listLinks();
      state = state.copyWith(busy: false, links: items, bannerMessage: msg);
      return true;
    } on AppFailure catch (failure) {
      state = state.copyWith(busy: false, error: failure);
      return false;
    }
  }

  Future<void> accept(String linkId) => _mutate(() => _repo.accept(linkId));
  Future<void> decline(String linkId) => _mutate(() => _repo.decline(linkId));
  Future<void> endOrCancel(String linkId) => _mutate(() => _repo.endOrCancel(linkId));

  Future<void> _mutate(Future<CareLinkItem> Function() fn) async {
    state = state.copyWith(busy: true, clearError: true, clearBanner: true);
    try {
      final updated = await fn();
      final next = [
        for (final item in state.links)
          if (item.linkId == updated.linkId) updated else item,
      ];
      state = state.copyWith(busy: false, links: next);
    } on AppFailure catch (failure) {
      state = state.copyWith(busy: false, error: failure);
    }
  }
}
