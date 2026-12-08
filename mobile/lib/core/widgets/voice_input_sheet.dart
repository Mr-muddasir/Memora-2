import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/device/audio_services.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/layout/window_class.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/core/widgets/app_button.dart';
import 'package:memora/core/widgets/app_text_field.dart';
import 'package:memora/core/widgets/notice_banner.dart';

/// Callback that uploads a recorded audio clip for speech-to-text and returns the recognized string.
typedef SpeechRecognizerCallback = Future<String> Function(RecordedClip clip);

/// Reusable voice-to-text modal (bottom sheet on phones, dialog on tablets).
///
/// Guides the user through:
/// 1. Checking microphone permission (showing Settings instructions if denied)
/// 2. Recording up to [maxSeconds] with a live timer
/// 3. Sending the clip to [onRecognize] for transcription
/// 4. Letting the user review/edit the recognized text before confirming.
class VoiceInputSheet extends ConsumerStatefulWidget {
  const new({
    required this.title,
    required this.onRecognize,
    super.key,
    this.maxSeconds = 30,
  });

  final String title;
  final SpeechRecognizerCallback onRecognize;
  final int maxSeconds;

  /// Opens [VoiceInputSheet] as a bottom sheet on compact windows or a dialog on larger screens.
  static Future<String?> show(
    BuildContext context, {
    required String title,
    required SpeechRecognizerCallback onRecognize,
  }) {
    final wClass = windowClassOf(context);
    if (wClass == WindowClass.compact) {
      return showModalBottomSheet<String>(
        context: context,
        isScrollControlled: true,
        backgroundColor: context.colors.surface,
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(
            top: Radius.circular(MemoraRadii.button),
          ),
        ),
        builder: (_) => VoiceInputSheet(title: title, onRecognize: onRecognize),
      );
    }
    return showDialog<String>(
      context: context,
      builder: (_) => Dialog(
        backgroundColor: context.colors.surface,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(MemoraRadii.button),
        ),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 480),
          child: VoiceInputSheet(title: title, onRecognize: onRecognize),
        ),
      ),
    );
  }

  @override
  ConsumerState<VoiceInputSheet> createState() => _VoiceInputSheetState();
}

enum _VoiceInputStage { idle, recording, recognizing, review, permissionDenied }

class _VoiceInputSheetState extends ConsumerState<VoiceInputSheet> {
  late final AudioRecorderService _recorder =
      ref.read(audioRecorderFactoryProvider)();
  final _textController = TextEditingController();
  _VoiceInputStage _stage = _VoiceInputStage.idle;
  int _elapsedSeconds = 0;
  Timer? _timer;
  String? _errorMessage;

  @override
  void dispose() {
    _timer?.cancel();
    _textController.dispose();
    unawaited(_recorder.dispose());
    super.dispose();
  }

  /// Checks mic permission, starts recording, and auto-stops once `maxSeconds` is reached.
  Future<void> _start() async {
    setState(() => _errorMessage = null);
    final allowed = await _recorder.hasPermission();
    if (!allowed) {
      if (mounted) {
        setState(() => _stage = _VoiceInputStage.permissionDenied);
      }
      return;
    }
    await _recorder.startRecording();
    if (!mounted) return;
    setState(() {
      _stage = _VoiceInputStage.recording;
      _elapsedSeconds = 0;
    });
    _timer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (!mounted) return;
      final next = _elapsedSeconds + 1;
      setState(() => _elapsedSeconds = next);
      if (next >= widget.maxSeconds) {
        unawaited(_stopAndRecognize());
      }
    });
  }

  /// Stops recording, runs `widget.onRecognize`, and moves to the editable review stage.
  Future<void> _stopAndRecognize() async {
    _timer?.cancel();
    setState(() => _stage = _VoiceInputStage.recognizing);
    final clip = await _recorder.stopRecording();
    if (clip == null) {
      if (mounted) {
        setState(() {
          _stage = _VoiceInputStage.idle;
          _errorMessage = 'No recording captured. Please try again.';
        });
      }
      return;
    }

    try {
      final recognized = await widget.onRecognize(clip);
      if (!mounted) return;
      _textController.text = recognized;
      setState(() {
        _stage = _VoiceInputStage.review;
        _errorMessage = null;
      });
    } on AppFailure catch (failure) {
      if (!mounted) return;
      setState(() {
        _stage = _VoiceInputStage.idle;
        _errorMessage = failure.message;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final viewInsets = MediaQuery.viewInsetsOf(context);
    return SafeArea(
      child: Padding(
        padding: EdgeInsets.fromLTRB(
          MemoraSpacing.xl,
          MemoraSpacing.xl,
          MemoraSpacing.xl,
          MemoraSpacing.xl + viewInsets.bottom,
        ),
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(widget.title, style: context.textStyles.titleLarge),
              const SizedBox(height: MemoraSpacing.xs),
              // Mandatory FR-M4-07 notice on every voice recording screen
              Text('English only.', style: context.textStyles.bodySmall),
              const SizedBox(height: MemoraSpacing.md),
              if (_errorMessage != null) ...[
                NoticeBanner(
                  text: _errorMessage!,
                  variant: NoticeBannerVariant.disclaimer,
                ),
                const SizedBox(height: MemoraSpacing.md),
              ],
              if (_stage == _VoiceInputStage.permissionDenied) ...[
                const NoticeBanner(
                  text:
                      'Microphone permission is turned off. To speak your input, open Android Settings > Apps > Memora > Permissions and allow Microphone.',
                  variant: NoticeBannerVariant.disclaimer,
                ),
                const SizedBox(height: MemoraSpacing.md),
                AppButton(
                  label: 'Close',
                  variant: AppButtonVariant.secondary,
                  expand: true,
                  onPressed: () => Navigator.of(context).pop(),
                ),
              ] else if (_stage == _VoiceInputStage.review) ...[
                AppTextField(
                  label: 'Recognized text (you can edit before using)',
                  controller: _textController,
                  maxLines: 3,
                ),
                const SizedBox(height: MemoraSpacing.md),
                AppButton(
                  label: 'Use this text',
                  icon: AppIconName.check,
                  expand: true,
                  onPressed: () {
                    final clean = _textController.text.trim();
                    if (clean.isNotEmpty) {
                      Navigator.of(context).pop(clean);
                    }
                  },
                ),
                const SizedBox(height: MemoraSpacing.xs),
                AppButton(
                  label: 'Record again',
                  variant: AppButtonVariant.secondary,
                  expand: true,
                  onPressed: () => setState(() => _stage = _VoiceInputStage.idle),
                ),
                const SizedBox(height: MemoraSpacing.xs),
                AppButton(
                  label: 'Cancel',
                  variant: AppButtonVariant.text,
                  expand: true,
                  onPressed: () => Navigator.of(context).pop(),
                ),
              ] else ...[
                Center(
                  child: Column(
                    children: [
                      Text(
                        _stage == _VoiceInputStage.recording
                            ? '00:${_elapsedSeconds.toString().padLeft(2, '0')}'
                            : (_stage == _VoiceInputStage.recognizing
                                ? 'Writing down your words...'
                                : 'Tap the microphone to start speaking'),
                        style: context.textStyles.headlineMedium?.copyWith(
                          fontFeatures: const [FontFeature.tabularFigures()],
                        ),
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: MemoraSpacing.lg),
                      AppIconButton(
                        icon: _stage == _VoiceInputStage.recording
                            ? AppIconName.stop
                            : AppIconName.mic,
                        size: 32,
                        semanticLabel: _stage == _VoiceInputStage.recording
                            ? 'Stop recording'
                            : 'Start recording',
                        color: context.colors.onPrimary,
                        backgroundColor: context.colors.primary,
                        onPressed: _stage == _VoiceInputStage.recognizing
                            ? null
                            : (_stage == _VoiceInputStage.recording
                                ? _stopAndRecognize
                                : _start),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: MemoraSpacing.lg),
                AppButton(
                  label: 'Cancel',
                  variant: AppButtonVariant.text,
                  expand: true,
                  onPressed: () => Navigator.of(context).pop(),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
