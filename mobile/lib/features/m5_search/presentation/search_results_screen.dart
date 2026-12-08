import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/graphics/illustration.dart';
import 'package:memora/core/layout/window_class.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/core/widgets/notice_banner.dart';
import 'package:memora/core/widgets/search_bar_with_mic.dart';
import 'package:memora/core/widgets/states.dart';
import 'package:memora/core/widgets/voice_input_sheet.dart';
import 'package:memora/features/m5_search/domain/search_models.dart';
import 'package:memora/features/m5_search/presentation/search_controller.dart';

/// S-14 Search Results screen (FR-M5-03..13, FR-M10-10/11, DESIGN.md §6.3, §8).
class SearchResultsScreen extends ConsumerStatefulWidget {
  const new({super.key, this.initialQuery = ''});

  final String initialQuery;

  @override
  ConsumerState<SearchResultsScreen> createState() =>
      _SearchResultsScreenState();
}

class _SearchResultsScreenState extends ConsumerState<SearchResultsScreen> {
  late final TextEditingController _queryController =
      TextEditingController(text: widget.initialQuery);

  @override
  void initState() {
    super.initState();
    // If opened with a pre-filled `?q=...` query (e.g. from Patient Home), execute search immediately.
    if (widget.initialQuery.trim().isNotEmpty) {
      unawaited(
        Future.microtask(
          () => ref
              .read(searchControllerProvider.notifier)
              .runSearch(widget.initialQuery),
        ),
      );
    }
  }

  @override
  void dispose() {
    _queryController.dispose();
    super.dispose();
  }

  /// Opens [VoiceInputSheet] to record a spoken query, updates the text box, and runs search.
  Future<void> _onMicTap() async {
    final recognized = await VoiceInputSheet.show(
      context,
      title: 'Speak your search',
      onRecognize: (clip) =>
          ref.read(searchRepositoryProvider).recognizeVoiceQuery(clip),
    );
    if (recognized != null && mounted) {
      _queryController.text = recognized;
      await ref.read(searchControllerProvider.notifier).runSearch(recognized);
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(searchControllerProvider);
    final pad = horizontalPaddingFor(windowClassOf(context));

    return Scaffold(
      appBar: AppBar(title: const Text('Search')),
      body: SafeArea(
        child: Padding(
          padding: EdgeInsets.all(pad),
          child: ContentWidth(
            maxWidth: 720,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                SearchBarWithMic(
                  controller: _queryController,
                  onSubmitted: (q) =>
                      ref.read(searchControllerProvider.notifier).runSearch(q),
                  onMicTap: () => unawaited(_onMicTap()),
                ),
                const SizedBox(height: MemoraSpacing.lg),
                Expanded(child: _buildBody(context, state)),
              ],
            ),
          ),
        ),
      ),
    );
  }

  /// Renders loading skeletons, error state, prompt state, or one of the 4 [SearchResultKind] views.
  Widget _buildBody(BuildContext context, SearchState state) {
    if (state.loading) {
      return const Column(
        children: [
          SkeletonBox(height: 112),
          SizedBox(height: MemoraSpacing.sm),
          SkeletonBox(height: 112),
          SizedBox(height: MemoraSpacing.sm),
          SkeletonBox(height: 112),
        ],
      );
    }

    if (state.error != null) {
      return ErrorState(
        message: state.error!.message,
        isOffline: state.error is OfflineFailure,
        onRetry: () =>
            ref.read(searchControllerProvider.notifier).runSearch(state.query),
      );
    }

    final outcome = state.outcome;
    if (outcome == null) {
      return const EmptyState(
        illustration: IllustrationName.noResults,
        title: 'Search your memories',
        message: 'Type or speak a question to search across your saved notes and records.',
      );
    }

    return switch (outcome.kind) {
      SearchResultKind.empty => EmptyState(
          illustration: IllustrationName.noResults,
          title: 'No matching memories found.',
          message: outcome.message ?? 'No matching memories found.',
        ),
      SearchResultKind.itemNotFound => _ItemNotFoundView(
          outcome: outcome,
          onOpenMemory: (id) =>
              unawaited(context.push('${AppRoutes.patientHome}/memories/$id')),
        ),
      SearchResultKind.itemAnswer => _ItemAnswerView(
          outcome: outcome,
          onOpenMemory: (id) =>
              unawaited(context.push('${AppRoutes.patientHome}/memories/$id')),
        ),
      SearchResultKind.results => _ResultsList(
          hits: outcome.items,
          onOpenMemory: (id) =>
              unawaited(context.push('${AppRoutes.patientHome}/memories/$id')),
        ),
    };
  }
}

/// Renders the ranked list of matching memory passages returned for a general search.
class _ResultsList extends StatelessWidget {
  const new({required this.hits, required this.onOpenMemory});

  final List<RankedMemoryHit> hits;
  final ValueChanged<String> onOpenMemory;

  @override
  Widget build(BuildContext context) {
    return ListView.separated(
      itemCount: hits.length,
      separatorBuilder: (_, _) => const SizedBox(height: MemoraSpacing.sm),
      itemBuilder: (context, index) => _SearchHitCard(
        hit: hits[index],
        onTap: () => onOpenMemory(hits[index].memoryId),
      ),
    );
  }
}

/// Renders the "no photo of this item" notice plus any related text memories if present.
class _ItemNotFoundView extends StatelessWidget {
  const new({required this.outcome, required this.onOpenMemory});

  final SearchOutcome outcome;
  final ValueChanged<String> onOpenMemory;

  @override
  Widget build(BuildContext context) {
    if (outcome.items.isEmpty) {
      return EmptyState(
        illustration: IllustrationName.itemNotFound,
        title: outcome.message ?? 'No photo of this item has been saved.',
        message: 'Try saving a photograph of your item first.',
      );
    }

    return ListView(
      children: [
        NoticeBanner(
          icon: AppIconName.key,
          text: outcome.message ?? 'No photo of this item has been saved.',
        ),
        const SizedBox(height: MemoraSpacing.lg),
        Text('Related saved memories', style: context.textStyles.titleLarge),
        const SizedBox(height: MemoraSpacing.sm),
        for (final hit in outcome.items) ...[
          _SearchHitCard(
            hit: hit,
            onTap: () => onOpenMemory(hit.memoryId),
          ),
          const SizedBox(height: MemoraSpacing.sm),
        ],
      ],
    );
  }
}

/// Renders a structured item-location answer (latest sighting card + earlier sightings list).
class _ItemAnswerView extends StatelessWidget {
  const new({required this.outcome, required this.onOpenMemory});

  final SearchOutcome outcome;
  final ValueChanged<String> onOpenMemory;

  @override
  Widget build(BuildContext context) {
    final latest = outcome.latestSighting;
    if (latest == null) {
      return const EmptyState(
        illustration: IllustrationName.itemNotFound,
        title: 'No photo of this item has been saved.',
        message: 'Try saving a photograph of your item first.',
      );
    }

    final c = context.colors;
    final formattedTime =
        DateFormat('EEE d MMM yyyy, h:mm a').format(latest.sightedAt.toLocal());

    return ListView(
      children: [
        Container(
          padding: const EdgeInsets.all(MemoraSpacing.lg),
          decoration: BoxDecoration(
            color: c.surface,
            borderRadius: BorderRadius.circular(MemoraRadii.card),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  AppIcon(AppIconName.key, size: 28, color: c.primary),
                  const SizedBox(width: MemoraSpacing.sm),
                  Expanded(
                    child: Text(
                      latest.itemName,
                      style: context.textStyles.headlineMedium,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: MemoraSpacing.md),
              Row(
                children: [
                  AppIcon(AppIconName.pin, color: c.inkSoft),
                  const SizedBox(width: MemoraSpacing.xs),
                  Expanded(
                    child: Text(
                      latest.placeLabel,
                      style: context.textStyles.titleLarge,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: MemoraSpacing.xs),
              Text(formattedTime, style: context.textStyles.bodySmall),
              const SizedBox(height: MemoraSpacing.md),
              NoticeBanner(
                text: outcome.statement ??
                    'Last seen in a photo taken on $formattedTime. The item may have moved.',
              ),
            ],
          ),
        ),
        if (outcome.earlierSightings.isNotEmpty) ...[
          const SizedBox(height: MemoraSpacing.xl),
          Text('Earlier sightings', style: context.textStyles.titleLarge),
          const SizedBox(height: MemoraSpacing.sm),
          for (final earlier in outcome.earlierSightings) ...[
            Container(
              padding: const EdgeInsets.all(MemoraSpacing.md),
              decoration: BoxDecoration(
                color: c.surface,
                borderRadius: BorderRadius.circular(MemoraRadii.card),
              ),
              child: Row(
                children: [
                  AppIcon(AppIconName.pin, color: c.inkSoft),
                  const SizedBox(width: MemoraSpacing.sm),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          earlier.placeLabel,
                          style: context.textStyles.bodyMedium,
                        ),
                        Text(
                          DateFormat('EEE d MMM, h:mm a')
                              .format(earlier.sightedAt.toLocal()),
                          style: context.textStyles.bodySmall,
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: MemoraSpacing.sm),
          ],
        ],
      ],
    );
  }
}

/// Card showing a single ranked search hit with type icon, timestamp, matching passage, and author.
class _SearchHitCard extends StatelessWidget {
  const new({required this.hit, required this.onTap});

  final RankedMemoryHit hit;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final formattedDate =
        DateFormat('EEE d MMM, h:mm a').format(hit.createdAt.toLocal());
    final authorRoleLabel =
        hit.authorRole == UserRole.doctor ? 'Doctor' : 'Patient';

    return Material(
      color: c.surface,
      borderRadius: BorderRadius.circular(MemoraRadii.card),
      child: InkWell(
        borderRadius: BorderRadius.circular(MemoraRadii.card),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(MemoraSpacing.md),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    width: 40,
                    height: 40,
                    decoration: BoxDecoration(
                      color: c.primarySoft,
                      borderRadius: BorderRadius.circular(MemoraRadii.small),
                    ),
                    child: Center(
                      child: AppIcon(hit.kind.icon, color: c.primary),
                    ),
                  ),
                  const SizedBox(width: MemoraSpacing.sm),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(hit.kind.label, style: context.textStyles.bodyMedium),
                        Text(formattedDate, style: context.textStyles.bodySmall),
                      ],
                    ),
                  ),
                  AppIcon(AppIconName.chevron, color: c.inkSoft),
                ],
              ),
              const SizedBox(height: MemoraSpacing.sm),
              Text(
                hit.matchingPassage,
                style: context.textStyles.bodyLarge,
                maxLines: 4,
                overflow: TextOverflow.ellipsis,
              ),
              if (hit.kind.isConsultationRecord && hit.authorName.isNotEmpty) ...[
                const SizedBox(height: MemoraSpacing.xs),
                Text(
                  'Saved by ${hit.authorName} ($authorRoleLabel)',
                  style: context.textStyles.bodySmall,
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
