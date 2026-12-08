import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/graphics/illustration.dart';
import 'package:memora/core/layout/window_class.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/core/widgets/app_button.dart';
import 'package:memora/core/widgets/memory_card.dart';
import 'package:memora/core/widgets/notice_banner.dart';
import 'package:memora/core/widgets/search_bar_with_mic.dart';
import 'package:memora/core/widgets/states.dart';
import 'package:memora/core/widgets/voice_input_sheet.dart';
import 'package:memora/features/m1_auth/presentation/auth_controller.dart';
import 'package:memora/features/m2_links/presentation/care_links_controller.dart';
import 'package:memora/features/m3_memories/domain/memory_models.dart';
import 'package:memora/features/m3_memories/presentation/add_memory_sheet.dart';
import 'package:memora/features/m3_memories/presentation/memories_controller.dart';
import 'package:memora/features/m3_memories/presentation/memory_detail_screen.dart';
import 'package:memora/features/m3_memories/presentation/memory_editors.dart';
import 'package:memora/features/m3_memories/presentation/voice_recorder_screen.dart';
import 'package:memora/features/m5_search/presentation/search_controller.dart';

/// S-05 Patient Home / Dashboard (DESIGN.md §5.3, §8, FR-M10-01..13, NFR-USAB-04).
class PatientHomeScreen extends ConsumerStatefulWidget {
  const new({super.key});

  @override
  ConsumerState<PatientHomeScreen> createState() => _PatientHomeScreenState();
}

class _PatientHomeScreenState extends ConsumerState<PatientHomeScreen> {
  final _scrollController = ScrollController();
  final _searchController = TextEditingController();
  Timer? _pollTimer;
  String? _selectedMemoryId;

  @override
  void initState() {
    super.initState();
    _scrollController.addListener(_onScroll);
    unawaited(
      Future.microtask(() async {
        await Future.wait([
          ref.read(patientMemoriesControllerProvider.notifier).load(),
          ref.read(careLinksControllerProvider.notifier).load(),
        ]);
        _syncPolling();
      }),
    );
  }

  @override
  void dispose() {
    _pollTimer?.cancel();
    _scrollController.dispose();
    _searchController.dispose();
    super.dispose();
  }

  /// Triggers infinite-scroll pagination when the user nears the bottom of the feed.
  void _onScroll() {
    if (_scrollController.position.extentAfter < 240) {
      unawaited(ref.read(patientMemoriesControllerProvider.notifier).loadMore());
    }
  }

  /// Starts or stops a 3-second poll timer while any memory is still processing on the server.
  void _syncPolling() {
    final hasProcessing = ref.read(patientMemoriesControllerProvider).hasProcessing;
    if (hasProcessing && (_pollTimer == null || !_pollTimer!.isActive)) {
      _pollTimer = Timer.periodic(const Duration(seconds: 3), (_) async {
        await ref
            .read(patientMemoriesControllerProvider.notifier)
            .refreshProcessingItems();
        if (!mounted ||
            !ref.read(patientMemoriesControllerProvider).hasProcessing) {
          _pollTimer?.cancel();
        }
      });
    } else if (!hasProcessing) {
      _pollTimer?.cancel();
    }
  }

  /// Opens the chosen memory creation screen and starts polling if a new memory was created.
  Future<void> _openAddChoice(AddMemoryChoice choice) async {
    switch (choice) {
      case AddMemoryChoice.textNote:
        final created = await Navigator.of(context).push<MemoryItem>(
          MaterialPageRoute(builder: (_) => const TextNoteEditorScreen()),
        );
        if (created != null) _syncPolling();
      case AddMemoryChoice.transcript:
        final created = await Navigator.of(context).push<MemoryItem>(
          MaterialPageRoute(builder: (_) => const TranscriptEditorScreen()),
        );
        if (created != null) _syncPolling();
      case AddMemoryChoice.voiceNote:
        final created = await Navigator.of(context).push<MemoryItem>(
          MaterialPageRoute(builder: (_) => const VoiceNoteRecorderScreen()),
        );
        if (created != null) _syncPolling();
      case AddMemoryChoice.photo:
        _showPhaseNotice('Photo capture and item detection arrive in Phase 4.');
    }
  }

  /// Navigates to the Search Results screen with the typed query.
  Future<void> _openSearch(String query) async {
    final trimmed = query.trim();
    if (trimmed.isEmpty) return;
    await context.push(
      '${AppRoutes.patientHome}/search?q=${Uri.encodeQueryComponent(trimmed)}',
    );
  }

  /// Opens [VoiceInputSheet] to record a spoken query, fills the search bar, and runs search.
  Future<void> _openVoiceSearch() async {
    final recognized = await VoiceInputSheet.show(
      context,
      title: 'Speak your search',
      onRecognize: (clip) =>
          ref.read(searchRepositoryProvider).recognizeVoiceQuery(clip),
    );
    if (recognized != null && mounted) {
      _searchController.text = recognized;
      await _openSearch(recognized);
    }
  }

  Future<void> _openAddSheet() async {
    final choice = await AddMemorySheet.show(context);
    if (choice != null && mounted) {
      await _openAddChoice(choice);
    }
  }

  Future<void> _pickDateRange(MemoryFilter current) async {
    final now = DateTime.now();
    final picked = await showDateRangePicker(
      context: context,
      firstDate: DateTime(2020),
      lastDate: now.add(const Duration(days: 1)),
    );
    if (picked != null && mounted) {
      final endOfDay = DateTime(
        picked.end.year,
        picked.end.month,
        picked.end.day,
        23,
        59,
        59,
      );
      await ref.read(patientMemoriesControllerProvider.notifier).applyFilter(
            current.copyWith(dateFrom: picked.start, dateTo: endOfDay),
          );
    }
  }

  Future<void> _promptItemFilter(MemoryFilter current) async {
    final ctrl = TextEditingController(text: current.itemName ?? '');
    final chosen = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Filter by item name'),
        content: TextField(
          controller: ctrl,
          decoration: const InputDecoration(hintText: 'e.g. keys, glasses'),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text('Cancel'),
          ),
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(ctrl.text.trim()),
            child: const Text('Search'),
          ),
        ],
      ),
    );
    ctrl.dispose();
    if (chosen != null && mounted) {
      await ref.read(patientMemoriesControllerProvider.notifier).applyFilter(
            chosen.isEmpty
                ? current.copyWith(clearItem: true)
                : current.copyWith(itemName: chosen),
          );
    }
  }

  void _showPhaseNotice(String message) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(message)),
    );
  }

  /// Opens a memory detail view: inline in the right pane on tablets, or pushed on phones.
  void _openMemory(MemoryItem item, WindowClass wClass) {
    if (wClass == WindowClass.expanded) {
      setState(() => _selectedMemoryId = item.memoryId);
      return;
    }
    unawaited(context.push('${AppRoutes.patientHome}/memories/${item.memoryId}'));
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authControllerProvider);
    final memState = ref.watch(patientMemoriesControllerProvider);
    final linksState = ref.watch(careLinksControllerProvider);
    final wClass = windowClassOf(context);
    final pad = horizontalPaddingFor(wClass);

    final firstName = switch (auth.session) {
      AuthenticatedSession(:final name) when name.trim().isNotEmpty =>
        name.trim().split(' ').first,
      _ => 'there',
    };
    final initials = firstName.isNotEmpty ? firstName[0].toUpperCase() : 'P';

    final listPane = RefreshIndicator(
      onRefresh: () async {
        await Future.wait([
          ref.read(patientMemoriesControllerProvider.notifier).load(),
          ref.read(careLinksControllerProvider.notifier).load(),
        ]);
        _syncPolling();
      },
      child: CustomScrollView(
        controller: _scrollController,
        physics: const AlwaysScrollableScrollPhysics(),
        slivers: [
          SliverPadding(
            padding: EdgeInsets.fromLTRB(pad, MemoraSpacing.md, pad, MemoraSpacing.md),
            sliver: SliverToBoxAdapter(
              child: ContentWidth(
                maxWidth: wClass == WindowClass.medium ? 760 : 640,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    // Greeting + profile avatar (DESIGN.md §8)
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            'Good day, $firstName',
                            style: context.textStyles.headlineMedium,
                          ),
                        ),
                        Semantics(
                          button: true,
                          label: 'Open profile',
                          child: InkWell(
                            customBorder: const CircleBorder(),
                            onTap: () => context.push(
                              AppRoutes.profileFor(UserRole.patient),
                            ),
                            child: ConstrainedBox(
                              constraints: const BoxConstraints(
                                minWidth: MemoraSpacing.minTouchTarget,
                                minHeight: MemoraSpacing.minTouchTarget,
                              ),
                              child: Center(
                                child: CircleAvatar(
                                  radius: 20,
                                  backgroundColor: context.colors.primary,
                                  child: Text(
                                    initials,
                                    style: context.textStyles.labelLarge?.copyWith(
                                      color: context.colors.onPrimary,
                                    ),
                                  ),
                                ),
                              ),
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: MemoraSpacing.md),

                    // First primary element on Home: SearchBarWithMic (NFR-USAB-04)
                    SearchBarWithMic(
                      controller: _searchController,
                      onSubmitted: (q) => unawaited(_openSearch(q)),
                      onMicTap: () => unawaited(_openVoiceSearch()),
                    ),
                    const SizedBox(height: MemoraSpacing.lg),

                    // Quick-add row (Note, Voice, Photo, Transcript — DESIGN.md §8)
                    SingleChildScrollView(
                      scrollDirection: Axis.horizontal,
                      child: Row(
                        children: [
                          _QuickAddTile(
                            label: 'Note',
                            icon: AppIconName.note,
                            onTap: () => _openAddChoice(AddMemoryChoice.textNote),
                          ),
                          const SizedBox(width: MemoraSpacing.sm),
                          _QuickAddTile(
                            label: 'Voice',
                            icon: AppIconName.voice,
                            onTap: () => _openAddChoice(AddMemoryChoice.voiceNote),
                          ),
                          const SizedBox(width: MemoraSpacing.sm),
                          _QuickAddTile(
                            label: 'Photo',
                            icon: AppIconName.photo,
                            onTap: () => _openAddChoice(AddMemoryChoice.photo),
                          ),
                          const SizedBox(width: MemoraSpacing.sm),
                          _QuickAddTile(
                            label: 'Transcript',
                            icon: AppIconName.transcript,
                            onTap: () => _openAddChoice(AddMemoryChoice.transcript),
                          ),
                        ],
                      ),
                    ),

                    // Pending link requests banner (FR-M10-13, DESIGN.md §8)
                    if (linksState.pending.isNotEmpty) ...[
                      const SizedBox(height: MemoraSpacing.lg),
                      NoticeBanner(
                        icon: AppIconName.links,
                        text:
                            '${linksState.pending.length} pending care link '
                            '${linksState.pending.length == 1 ? "request" : "requests"}.',
                        action: AppButton(
                          label: 'Review',
                          variant: AppButtonVariant.text,
                          onPressed: () =>
                              context.push(AppRoutes.linksFor(UserRole.patient)),
                        ),
                      ),
                    ],

                    // Summary cards (shown in left column unless expanded shows them right)
                    if (wClass != WindowClass.expanded) ...[
                      const SizedBox(height: MemoraSpacing.lg),
                      const _DashboardOverviewCards(),
                    ],

                    const SizedBox(height: MemoraSpacing.xl),
                    Text('Your memories', style: context.textStyles.titleLarge),
                    const SizedBox(height: MemoraSpacing.sm),

                    // Combined AND filter chips + Clear filters (FR-M10-03..07)
                    _FilterBar(
                      filter: memState.filter,
                      onSelectKind: (kind) => ref
                          .read(patientMemoriesControllerProvider.notifier)
                          .applyFilter(
                            kind == null
                                ? memState.filter.copyWith(clearKind: true)
                                : memState.filter.copyWith(kind: kind),
                          ),
                      onPickDates: () => _pickDateRange(memState.filter),
                      onPickItem: () => _promptItemFilter(memState.filter),
                      onClearAll: () => ref
                          .read(patientMemoriesControllerProvider.notifier)
                          .clearFilters(),
                    ),
                  ],
                ),
              ),
            ),
          ),
          _buildMemorySliver(context, memState, wClass, pad),
        ],
      ),
    );

    // Compact/medium screens show the single-column feed; expanded (tablet) shows a two-pane master-detail view.
    if (wClass != WindowClass.expanded) {
      return Scaffold(body: SafeArea(child: listPane));
    }

    return Scaffold(
      body: SafeArea(
        child: TwoPane(
          primaryWidth: 420,
          primary: listPane,
          secondary: _selectedMemoryId != null
              ? MemoryDetailPane(
                  memoryId: _selectedMemoryId!,
                  onDeleted: () => setState(() => _selectedMemoryId = null),
                )
              : SingleChildScrollView(
                  padding: EdgeInsets.all(pad),
                  child: const ContentWidth(child: _DashboardOverviewCards()),
                ),
        ),
      ),
    );
  }

/// Builds the memories sliver in one of 4 states: loading skeletons, error, empty, or paginated list.
  Widget _buildMemorySliver(
    BuildContext context,
    MemoriesListState memState,
    WindowClass wClass,
    double pad,
  ) {
    if (memState.loading && memState.items.isEmpty) {
      return SliverPadding(
        padding: EdgeInsets.symmetric(horizontal: pad),
        sliver: const SliverToBoxAdapter(
          child: ContentWidth(
            child: Column(
              children: [
                SkeletonBox(height: 112),
                SizedBox(height: MemoraSpacing.sm),
                SkeletonBox(height: 112),
                SizedBox(height: MemoraSpacing.sm),
                SkeletonBox(height: 112),
              ],
            ),
          ),
        ),
      );
    }

    if (memState.error != null && memState.items.isEmpty) {
      return SliverFillRemaining(
        hasScrollBody: false,
        child: ErrorState(
          message: memState.error!.message,
          isOffline: memState.error is OfflineFailure,
          onRetry: () => ref.read(patientMemoriesControllerProvider.notifier).load(),
        ),
      );
    }

    if (memState.items.isEmpty) {
      return SliverFillRemaining(
        hasScrollBody: false,
        child: EmptyState(
          illustration: memState.filter.isActive
              ? IllustrationName.noResults
              : IllustrationName.emptyMemories,
          title: memState.filter.isActive ? 'No matching memories' : 'Nothing saved yet',
          message: memState.filter.isActive
              ? 'No memories match all selected filters.'
              : 'Nothing saved yet. Add your first note, voice note or photo.',
          actionLabel: memState.filter.isActive ? 'Clear filters' : 'Add memory',
          onAction: memState.filter.isActive
              ? () =>
                  ref.read(patientMemoriesControllerProvider.notifier).clearFilters()
              : _openAddSheet,
        ),
      );
    }

    return SliverPadding(
      padding: EdgeInsets.fromLTRB(pad, 0, pad, MemoraSpacing.xxl),
      sliver: SliverList.separated(
        itemCount: memState.items.length + (memState.loadingMore ? 1 : 0),
        separatorBuilder: (_, _) => const SizedBox(height: MemoraSpacing.sm),
        itemBuilder: (context, index) {
          if (index >= memState.items.length) {
            return const ContentWidth(child: SkeletonBox(height: 96));
          }
          final item = memState.items[index];
          return ContentWidth(
            maxWidth: wClass == WindowClass.medium ? 760 : 640,
            child: MemoryCard(
              memory: item,
              selected: _selectedMemoryId == item.memoryId,
              onTap: () => _openMemory(item, wClass),
              onRetry: () => ref
                  .read(patientMemoriesControllerProvider.notifier)
                  .retryMemory(item.memoryId),
            ),
          );
        },
      ),
    );
  }
}

/// Horizontal quick-add shortcut button (Note, Voice, Photo, Transcript) on Patient Home.
class _QuickAddTile extends StatelessWidget {
  const new({
    required this.label,
    required this.icon,
    required this.onTap,
  });

  final String label;
  final AppIconName icon;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Material(
      color: c.surface,
      borderRadius: BorderRadius.circular(MemoraRadii.card),
      child: InkWell(
        borderRadius: BorderRadius.circular(MemoraRadii.card),
        onTap: onTap,
        child: ConstrainedBox(
          constraints: const BoxConstraints(minWidth: 92, minHeight: 88),
          child: Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: MemoraSpacing.sm,
              vertical: MemoraSpacing.sm,
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: 44,
                  height: 44,
                  decoration: BoxDecoration(
                    color: c.primarySoft,
                    borderRadius: BorderRadius.circular(MemoraRadii.small),
                  ),
                  child: Center(child: AppIcon(icon, size: 28, color: c.primary)),
                ),
                const SizedBox(height: MemoraSpacing.xs),
                Text(label, style: context.textStyles.labelLarge),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _DashboardOverviewCards extends StatelessWidget {
  const new();

  @override
  Widget build(BuildContext context) {
    final wClass = windowClassOf(context);
    const readingsCard = _OverviewCard(
      icon: AppIconName.readings,
      title: 'Latest readings',
      body: 'No readings yet. Blood pressure and blood sugar arrive in Phase 6.',
    );
    const reminderCard = _OverviewCard(
      icon: AppIconName.bell,
      title: 'Next reminder',
      body: 'No upcoming reminders yet. Reminders arrive in Phase 7.',
    );

    if (wClass == WindowClass.medium) {
      return const Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(child: readingsCard),
          SizedBox(width: MemoraSpacing.sm),
          Expanded(child: reminderCard),
        ],
      );
    }
    return const Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        readingsCard,
        SizedBox(height: MemoraSpacing.sm),
        reminderCard,
      ],
    );
  }
}

class _OverviewCard extends StatelessWidget {
  const new({
    required this.icon,
    required this.title,
    required this.body,
  });

  final AppIconName icon;
  final String title;
  final String body;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Container(
      padding: const EdgeInsets.all(MemoraSpacing.md),
      decoration: BoxDecoration(
        color: c.surface,
        borderRadius: BorderRadius.circular(MemoraRadii.card),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          AppIcon(icon, color: c.primary),
          const SizedBox(width: MemoraSpacing.sm),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: context.textStyles.bodyMedium),
                const SizedBox(height: MemoraSpacing.xxs),
                Text(
                  body,
                  style: context.textStyles.bodySmall?.copyWith(color: c.inkSoft),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Horizontal chip bar allowing the patient to combine type, date-range, and item filters.
class _FilterBar extends StatelessWidget {
  const new({
    required this.filter,
    required this.onSelectKind,
    required this.onPickDates,
    required this.onPickItem,
    required this.onClearAll,
  });

  final MemoryFilter filter;
  final ValueChanged<MemoryKind?> onSelectKind;
  final VoidCallback onPickDates;
  final VoidCallback onPickItem;
  final VoidCallback onClearAll;

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(
        children: [
          for (final kind in MemoryKind.values)
            Padding(
              padding: const EdgeInsets.only(right: MemoraSpacing.xs),
              child: FilterChip(
                label: Text(kind.label),
                selected: filter.kind == kind,
                onSelected: (selected) => onSelectKind(selected ? kind : null),
              ),
            ),
          Padding(
            padding: const EdgeInsets.only(right: MemoraSpacing.xs),
            child: FilterChip(
              label: Text(filter.dateFrom != null ? 'Date range ✓' : 'Date range'),
              selected: filter.dateFrom != null,
              onSelected: (_) => onPickDates(),
            ),
          ),
          Padding(
            padding: const EdgeInsets.only(right: MemoraSpacing.xs),
            child: FilterChip(
              label: Text(
                filter.itemName != null && filter.itemName!.isNotEmpty
                    ? 'Item: ${filter.itemName}'
                    : 'Item',
              ),
              selected: filter.itemName != null && filter.itemName!.isNotEmpty,
              onSelected: (_) => onPickItem(),
            ),
          ),
          if (filter.isActive)
            TextButton(
              onPressed: onClearAll,
              child: const Text('Clear filters'),
            ),
        ],
      ),
    );
  }
}
