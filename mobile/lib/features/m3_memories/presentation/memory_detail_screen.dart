import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/device/audio_services.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/layout/window_class.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/core/widgets/app_button.dart';
import 'package:memora/core/widgets/notice_banner.dart';
import 'package:memora/core/widgets/states.dart';
import 'package:memora/core/widgets/status_chip.dart';
import 'package:memora/features/m1_auth/presentation/auth_controller.dart';
import 'package:memora/features/m3_memories/domain/memory_models.dart';
import 'package:memora/features/m3_memories/presentation/memories_controller.dart';
import 'package:memora/features/m3_memories/presentation/memory_editors.dart';

/// S-13 Memory Detail screen (FR-M10-08, FR-M10-09, FR-M3-06, FR-M3-18..23, FR-M4-04/05).
class MemoryDetailScreen extends StatelessWidget {
  const new({required this.memoryId, super.key});

  final String memoryId;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Memory details')),
      body: SafeArea(
        child: MemoryDetailPane(
          memoryId: memoryId,
          onDeleted: () => Navigator.of(context).maybePop(),
        ),
      ),
    );
  }
}

/// Reusable detail pane used both in [MemoryDetailScreen] and in the right pane
/// of [TwoPane] on expanded tablet screens (DESIGN.md §5.3).
class MemoryDetailPane extends ConsumerStatefulWidget {
  const new({
    required this.memoryId,
    super.key,
    this.onDeleted,
  });

  final String memoryId;
  final VoidCallback? onDeleted;

  @override
  ConsumerState<MemoryDetailPane> createState() => _MemoryDetailPaneState();
}

class _MemoryDetailPaneState extends ConsumerState<MemoryDetailPane> {
  late final AudioPlayerService _player =
      ref.read(audioPlayerFactoryProvider)();
  StreamSubscription<bool>? _playSub;
  MemoryItem? _memory;
  AppFailure? _error;
  bool _loading = true;
  bool _playingAudio = false;
  bool _loadingAudio = false;

  @override
  void initState() {
    super.initState();
    _playSub = _player.isPlayingStream.listen((playing) {
      if (mounted) setState(() => _playingAudio = playing);
    });
    unawaited(_fetch());
  }

  @override
  void didUpdateWidget(covariant MemoryDetailPane oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.memoryId != widget.memoryId) {
      unawaited(_player.stop());
      unawaited(_fetch());
    }
  }

  @override
  void dispose() {
    unawaited(_playSub?.cancel());
    unawaited(_player.dispose());
    super.dispose();
  }

  /// Fetches the latest memory record from the API.
  Future<void> _fetch() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final item = await ref.read(memoryRepositoryProvider).getMemory(widget.memoryId);
      if (mounted) {
        setState(() {
          _memory = item;
          _loading = false;
        });
      }
    } on AppFailure catch (failure) {
      if (mounted) {
        setState(() {
          _error = failure;
          _loading = false;
        });
      }
    }
  }

  /// Downloads and plays (or stops) the audio bytes for a voice note memory.
  Future<void> _toggleAudioPlayback(MemoryItem item) async {
    if (_playingAudio) {
      await _player.stop();
      return;
    }
    setState(() => _loadingAudio = true);
    try {
      final bytes = await ref
          .read(memoryRepositoryProvider)
          .fetchVoiceAudio(item.memoryId);
      await _player.playBytes(bytes);
    } on AppFailure catch (failure) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(failure.message)),
        );
      }
    } finally {
      if (mounted) setState(() => _loadingAudio = false);
    }
  }

  /// Opens the appropriate editor screen for text notes, voice transcripts, or care notes.
  Future<void> _edit(MemoryItem item) async {
    MemoryItem? updated;
    if (item.kind == MemoryKind.textNote) {
      updated = await Navigator.of(context).push<MemoryItem>(
        MaterialPageRoute(builder: (_) => TextNoteEditorScreen(existing: item)),
      );
    } else if (item.kind == MemoryKind.voiceNote) {
      updated = await Navigator.of(context).push<MemoryItem>(
        MaterialPageRoute(
          builder: (_) => VoiceTranscriptEditorScreen(existing: item),
        ),
      );
    } else if (item.kind == MemoryKind.careNote) {
      updated = await Navigator.of(context).push<MemoryItem>(
        MaterialPageRoute(
          builder: (_) => CareNoteEditorScreen(
            patientId: item.ownerId,
            existing: item,
          ),
        ),
      );
    }
    if (updated != null && mounted) {
      setState(() => _memory = updated);
    }
  }

  Future<void> _retry(MemoryItem item) async {
    final updated = await ref
        .read(patientMemoriesControllerProvider.notifier)
        .retryMemory(item.memoryId);
    if (updated != null && mounted) {
      setState(() => _memory = updated);
    }
  }

  /// Asks for confirmation, stops audio playback, and deletes the memory.
  Future<void> _confirmDelete(MemoryItem item) async {
    final confirmed = await ConfirmDialog.show(
      context,
      title: 'Delete this ${item.kind.label.toLowerCase()}?',
      message:
          'This will permanently delete the record and its search index entries.',
    );
    if (!confirmed || !mounted) return;
    await _player.stop();
    final ok = await ref
        .read(patientMemoriesControllerProvider.notifier)
        .deleteMemory(item.memoryId);
    if (ok && mounted) {
      widget.onDeleted?.call();
    }
  }

  @override
  Widget build(BuildContext context) {
    final pad = horizontalPaddingFor(windowClassOf(context));
    if (_loading) {
      return Padding(
        padding: EdgeInsets.all(pad),
        child: const ContentWidth(
          child: Column(
            children: [
              SkeletonBox(height: 160),
              SizedBox(height: MemoraSpacing.md),
              SkeletonBox(height: 80),
            ],
          ),
        ),
      );
    }

    if (_error != null || _memory == null) {
      return ErrorState(
        message: _error?.message ?? 'The requested information was not found.',
        isOffline: _error is OfflineFailure,
        onRetry: _fetch,
      );
    }

    final item = _memory!;
    final c = context.colors;
    final session = ref.watch(authControllerProvider).session;
    final (actorId, actorRole) = switch (session) {
      AuthenticatedSession(:final userId, :final role) => (userId, role),
      _ => ('', UserRole.patient),
    };

    final canEdit = item.canEdit(actorId: actorId, actorRole: actorRole);
    final canDelete = item.canDelete(actorId: actorId, actorRole: actorRole);
    final canRetry = item.canRetry(actorId: actorId);
    final formattedDate = DateFormat('EEE d MMM yyyy, h:mm a').format(
      item.createdAt.toLocal(),
    );
    final authorRoleLabel = item.authorRole == UserRole.doctor ? 'Doctor' : 'Patient';
    final fullBody = item.text ?? item.transcript ?? item.preview;

    return SingleChildScrollView(
      padding: EdgeInsets.all(pad),
      child: ContentWidth(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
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
                      AppIcon(item.kind.icon, size: 28, color: c.primary),
                      const SizedBox(width: MemoraSpacing.sm),
                      Expanded(
                        child: Text(item.kind.label, style: context.textStyles.titleLarge),
                      ),
                    ],
                  ),
                  const SizedBox(height: MemoraSpacing.xs),
                  Text(formattedDate, style: context.textStyles.bodySmall),
                  if (item.kind.isConsultationRecord && item.authorName.isNotEmpty) ...[
                    const SizedBox(height: MemoraSpacing.xxs),
                    Text(
                      'Saved by ${item.authorName} ($authorRoleLabel)',
                      style: context.textStyles.labelLarge?.copyWith(color: c.inkSoft),
                    ),
                  ],
                  const SizedBox(height: MemoraSpacing.sm),
                  StatusChip(
                    status: item.status,
                    onRetry: canRetry ? () => _retry(item) : null,
                  ),
                  if (item.errorCode == 'NO_SPEECH') ...[
                    const SizedBox(height: MemoraSpacing.sm),
                    const NoticeBanner(
                      text:
                          'No speech was recognized in this recording. You can play the audio, retry, or edit the transcript by hand.',
                      variant: NoticeBannerVariant.disclaimer,
                    ),
                  ],
                  if (item.hasAudio) ...[
                    const SizedBox(height: MemoraSpacing.lg),
                    AppButton(
                      label: _loadingAudio
                          ? 'Loading audio...'
                          : (_playingAudio ? 'Stop audio' : 'Play voice recording'),
                      variant: AppButtonVariant.secondary,
                      icon: _playingAudio ? AppIconName.stop : AppIconName.play,
                      expand: true,
                      onPressed:
                          _loadingAudio ? null : () => _toggleAudioPlayback(item),
                    ),
                  ],
                  const SizedBox(height: MemoraSpacing.lg),
                  Divider(color: c.surfaceAlt),
                  const SizedBox(height: MemoraSpacing.lg),
                  if (item.kind == MemoryKind.voiceNote)
                    Padding(
                      padding: const EdgeInsets.only(bottom: MemoraSpacing.xs),
                      child: Text('Transcript', style: context.textStyles.labelLarge),
                    ),
                  SelectableText(
                    fullBody.isEmpty ? 'No text content yet.' : fullBody,
                    style: context.textStyles.bodyLarge,
                  ),
                ],
              ),
            ),
            if (canEdit || canDelete) ...[
              const SizedBox(height: MemoraSpacing.xl),
              Wrap(
                spacing: MemoraSpacing.sm,
                runSpacing: MemoraSpacing.sm,
                children: [
                  if (canEdit)
                    AppButton(
                      label: item.kind == MemoryKind.voiceNote
                          ? 'Edit transcript'
                          : 'Edit',
                      variant: AppButtonVariant.secondary,
                      icon: AppIconName.edit,
                      onPressed: () => _edit(item),
                    ),
                  if (canDelete)
                    AppButton(
                      label: 'Delete',
                      variant: AppButtonVariant.destructive,
                      icon: AppIconName.trash,
                      onPressed: () => _confirmDelete(item),
                    ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}
