import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/device/audio_services.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/layout/window_class.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/core/widgets/app_button.dart';
import 'package:memora/core/widgets/notice_banner.dart';
import 'package:memora/features/m3_memories/presentation/memories_controller.dart';

/// S-08 Voice Recorder screen (DESIGN.md §8, FR-M3-03..06, FR-M4-07).
/// Supports record, auto-stop at 5 minutes (`maxSeconds`), playback preview,
/// discard, and save.
class VoiceNoteRecorderScreen extends ConsumerStatefulWidget {
  const new({super.key, this.maxSeconds = 300});

  final int maxSeconds;

  @override
  ConsumerState<VoiceNoteRecorderScreen> createState() =>
      _VoiceNoteRecorderScreenState();
}

enum _RecorderPhase { idle, recording, recorded, permissionDenied }

class _VoiceNoteRecorderScreenState
    extends ConsumerState<VoiceNoteRecorderScreen> {
  late final AudioRecorderService _recorder = ref.read(
    audioRecorderFactoryProvider,
  )();
  late final AudioPlayerService _player = ref.read(
    audioPlayerFactoryProvider,
  )();

  _RecorderPhase _phase = _RecorderPhase.idle;
  int _elapsedSeconds = 0;
  double _level = 0.15;
  bool _playing = false;
  bool _autoStopped = false;
  RecordedClip? _clip;
  Timer? _timer;
  StreamSubscription<double>? _levelSub;
  StreamSubscription<bool>? _playSub;

  @override
  void initState() {
    super.initState();
    _playSub = _player.isPlayingStream.listen((playing) {
      if (mounted) setState(() => _playing = playing);
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    unawaited(_levelSub?.cancel());
    unawaited(_playSub?.cancel());
    unawaited(_player.dispose());
    unawaited(_recorder.dispose());
    super.dispose();
  }

  /// Checks mic permission, starts recording, subscribes to live audio levels, and auto-stops at `maxSeconds`.
  Future<void> _startRecording() async {
    final allowed = await _recorder.hasPermission();
    if (!allowed) {
      if (mounted) setState(() => _phase = _RecorderPhase.permissionDenied);
      return;
    }
    await _player.stop();
    await _recorder.startRecording();
    await _levelSub?.cancel();
    _levelSub = _recorder.levelStream.listen((lvl) {
      if (mounted) setState(() => _level = lvl);
    });
    if (!mounted) return;
    setState(() {
      _phase = _RecorderPhase.recording;
      _elapsedSeconds = 0;
      _autoStopped = false;
      _clip = null;
    });
    _timer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (!mounted) return;
      final next = _elapsedSeconds + 1;
      setState(() => _elapsedSeconds = next);
      if (next >= widget.maxSeconds) {
        _autoStopped = true;
        unawaited(_stopRecording());
      }
    });
  }

  /// Stops recording, reads the `.m4a` clip into memory, and transitions to preview/save mode.
  Future<void> _stopRecording() async {
    _timer?.cancel();
    unawaited(_levelSub?.cancel());
    _levelSub = null;
    final clip = await _recorder.stopRecording();
    if (!mounted) return;
    setState(() {
      _clip = clip;
      _level = 0.1;
      _phase = clip != null ? _RecorderPhase.recorded : _RecorderPhase.idle;
    });
  }

  Future<void> _togglePreviewPlayback() async {
    final clip = _clip;
    if (clip == null) return;
    if (_playing) {
      await _player.stop();
    } else {
      await _player.playBytes(clip.bytes);
    }
  }

  /// Discards the current recording (or cancels an active one) and resets to idle.
  Future<void> _discard() async {
    await _player.stop();
    if (_phase == _RecorderPhase.recording) {
      _timer?.cancel();
      await _recorder.cancelRecording();
    }
    if (!mounted) return;
    setState(() {
      _clip = null;
      _elapsedSeconds = 0;
      _autoStopped = false;
      _phase = _RecorderPhase.idle;
    });
  }

  /// Uploads the recorded voice clip via [PatientMemoriesController] and returns the created memory.
  Future<void> _save() async {
    final clip = _clip;
    if (clip == null) return;
    await _player.stop();
    final saved = await ref
        .read(patientMemoriesControllerProvider.notifier)
        .createVoiceNote(clip);
    if (saved != null && mounted) {
      Navigator.of(context).pop(saved);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final state = ref.watch(patientMemoriesControllerProvider);
    final pad = horizontalPaddingFor(windowClassOf(context));
    final mins = (_elapsedSeconds ~/ 60).toString().padLeft(2, '0');
    final secs = (_elapsedSeconds % 60).toString().padLeft(2, '0');

    return Scaffold(
      appBar: AppBar(title: const Text('Voice note')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: EdgeInsets.all(pad),
          child: ContentWidth(
            maxWidth: 480,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (state.error != null) ...[
                  NoticeBanner(
                    text: state.error!.message,
                    variant: NoticeBannerVariant.disclaimer,
                  ),
                  const SizedBox(height: MemoraSpacing.md),
                ],
                if (_phase == _RecorderPhase.permissionDenied) ...[
                  const NoticeBanner(
                    text: 'Microphone permission was denied. To record a voice note, open Android Settings > Apps > Memora > Permissions and allow Microphone.',
                    variant: NoticeBannerVariant.disclaimer,
                  ),
                  const SizedBox(height: MemoraSpacing.xl),
                  AppButton(
                    label: 'Cancel',
                    variant: AppButtonVariant.secondary,
                    expand: true,
                    onPressed: () => Navigator.of(context).pop(),
                  ),
                ] else ...[
                  if (_autoStopped) ...[
                    const NoticeBanner(
                      text: 'Maximum recording duration (5 minutes) reached. You can play back or save your recording.',
                    ),
                    const SizedBox(height: MemoraSpacing.md),
                  ],
                  const SizedBox(height: MemoraSpacing.xl),
                  Text(
                    '$mins:$secs',
                    style: context.textStyles.displaySmall?.copyWith(
                      fontFeatures: const [FontFeature.tabularFigures()],
                    ),
                    textAlign: TextAlign.center,
                  ),
                  const SizedBox(height: MemoraSpacing.xs),
                  // Mandatory FR-M4-07 notice on every voice recording screen
                  Text(
                    'English only.',
                    style: context.textStyles.bodySmall,
                    textAlign: TextAlign.center,
                  ),
                  const SizedBox(height: MemoraSpacing.lg),
                  Center(
                    child: SizedBox(
                      width: 140,
                      height: 36,
                      child: CustomPaint(
                        painter: _FiveBarLevelPainter(
                          level: _phase == _RecorderPhase.recording
                              ? _level
                              : 0.1,
                          color: c.primary,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: MemoraSpacing.xl),
                  if (_phase != _RecorderPhase.recorded)
                    Center(
                      child: Semantics(
                        button: true,
                        label: _phase == _RecorderPhase.recording
                            ? 'Stop recording'
                            : 'Start recording',
                        child: Material(
                          color: c.primary,
                          shape: const CircleBorder(),
                          child: InkWell(
                            key: const ValueKey('voice_record_button'),
                            customBorder: const CircleBorder(),
                            onTap: _phase == _RecorderPhase.recording
                                ? _stopRecording
                                : _startRecording,
                            child: SizedBox(
                              width: 72,
                              height: 72,
                              child: Center(
                                child: AppIcon(
                                  _phase == _RecorderPhase.recording
                                      ? AppIconName.stop
                                      : AppIconName.mic,
                                  size: 32,
                                  color: c.onPrimary,
                                ),
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                  if (_phase == _RecorderPhase.recorded && _clip != null) ...[
                    AppButton(
                      label: _playing ? 'Stop playback' : 'Play recording',
                      variant: AppButtonVariant.secondary,
                      icon: _playing ? AppIconName.stop : AppIconName.play,
                      expand: true,
                      onPressed: state.busy ? null : _togglePreviewPlayback,
                    ),
                    const SizedBox(height: MemoraSpacing.md),
                    AppButton(
                      label: state.busy ? 'Saving...' : 'Save',
                      icon: AppIconName.check,
                      expand: true,
                      onPressed: state.busy ? null : _save,
                    ),
                    const SizedBox(height: MemoraSpacing.xs),
                    AppButton(
                      label: 'Discard',
                      variant: AppButtonVariant.text,
                      expand: true,
                      onPressed: state.busy ? null : _discard,
                    ),
                  ] else ...[
                    const SizedBox(height: MemoraSpacing.xl),
                    AppButton(
                      label: 'Cancel',
                      variant: AppButtonVariant.text,
                      expand: true,
                      onPressed: () => Navigator.of(context).pop(),
                    ),
                  ],
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Simple 5-bar level indicator drawn with a CustomPainter (DESIGN.md §8).
class _FiveBarLevelPainter extends CustomPainter {
  const new({required this.level, required this.color});

  final double level;
  final Color color;

  static const List<double> _weights = [0.45, 0.75, 1.0, 0.75, 0.45];

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.fill;
    const barWidth = 10.0;
    final gap =
        (size.width - (barWidth * _weights.length)) / (_weights.length - 1);

    for (var i = 0; i < _weights.length; i++) {
      final h = (size.height * (0.2 + 0.8 * level * _weights[i])).clamp(
        6.0,
        size.height,
      );
      final left = i * (barWidth + gap);
      final top = (size.height - h) / 2;
      canvas.drawRRect(
        RRect.fromRectAndRadius(
          Rect.fromLTWH(left, top, barWidth, h),
          const Radius.circular(5),
        ),
        paint,
      );
    }
  }

  @override
  bool shouldRepaint(covariant _FiveBarLevelPainter oldDelegate) =>
      oldDelegate.level != level || oldDelegate.color != color;
}
