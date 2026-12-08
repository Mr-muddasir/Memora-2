import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/layout/window_class.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/core/widgets/app_button.dart';
import 'package:memora/core/widgets/app_text_field.dart';
import 'package:memora/core/widgets/notice_banner.dart';
import 'package:memora/features/m3_memories/domain/memory_models.dart';
import 'package:memora/features/m3_memories/presentation/memories_controller.dart';

/// S-07 Text Note create/edit screen (FR-M3-01, FR-M3-02, FR-M3-19).
class TextNoteEditorScreen extends ConsumerStatefulWidget {
  const new({super.key, this.existing});

  final MemoryItem? existing;

  @override
  ConsumerState<TextNoteEditorScreen> createState() => _TextNoteEditorScreenState();
}

class _TextNoteEditorScreenState extends ConsumerState<TextNoteEditorScreen> {
  late final TextEditingController _text = TextEditingController(
    text: widget.existing?.text ?? '',
  );
  String? _validationError;

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  /// Validates non-empty text and either creates a new note or updates `widget.existing`.
  Future<void> _save() async {
    final trimmed = _text.text.trim();
    if (trimmed.isEmpty) {
      setState(() => _validationError = 'Enter some text before saving.');
      return;
    }
    setState(() => _validationError = null);

    final notifier = ref.read(patientMemoriesControllerProvider.notifier);
    final saved = widget.existing == null
        ? await notifier.createTextNote(trimmed)
        : await notifier.updateMemory(
            memoryId: widget.existing!.memoryId,
            text: trimmed,
          );
    if (saved != null && mounted) {
      Navigator.of(context).pop(saved);
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(patientMemoriesControllerProvider);
    final pad = horizontalPaddingFor(windowClassOf(context));
    final isEdit = widget.existing != null;

    return Scaffold(
      appBar: AppBar(title: Text(isEdit ? 'Edit note' : 'New text note')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: EdgeInsets.all(pad),
          child: ContentWidth(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (_validationError != null || state.error != null) ...[
                  NoticeBanner(
                    text: _validationError ?? state.error!.message,
                    variant: NoticeBannerVariant.disclaimer,
                  ),
                  const SizedBox(height: MemoraSpacing.md),
                ],
                AppTextField(
                  label: 'Note text',
                  controller: _text,
                  hintText: 'Write what you want to remember...',
                  maxLines: 8,
                ),
                const SizedBox(height: MemoraSpacing.xl),
                AppButton(
                  label: state.busy ? 'Saving...' : 'Save',
                  expand: true,
                  onPressed: state.busy ? null : _save,
                ),
                const SizedBox(height: MemoraSpacing.xs),
                AppButton(
                  label: 'Cancel',
                  variant: AppButtonVariant.text,
                  expand: true,
                  onPressed: state.busy ? null : () => Navigator.of(context).pop(),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// S-11 Consultation Transcript screen: paste text OR choose a `.txt` file (FR-M3-10..13).
class TranscriptEditorScreen extends ConsumerStatefulWidget {
  const new({super.key, this.patientId});

  final String? patientId;

  @override
  ConsumerState<TranscriptEditorScreen> createState() =>
      _TranscriptEditorScreenState();
}

class _TranscriptEditorScreenState extends ConsumerState<TranscriptEditorScreen> {
  final _text = TextEditingController();
  PickedTxtFile? _pickedFile;
  String? _validationError;

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  /// Opens the OS file picker to select a `.txt` consultation transcript file.
  Future<void> _pickFile() async {
    final file = await ref.read(txtFilePickerProvider).pickTxtFile();
    if (file != null && mounted) {
      setState(() {
        _pickedFile = file;
        _validationError = null;
      });
    }
  }

  /// Uploads either the selected `.txt` file or the pasted transcript text.
  Future<void> _save() async {
    final notifier = ref.read(patientMemoriesControllerProvider.notifier);
    if (_pickedFile != null) {
      setState(() => _validationError = null);
      final saved = await notifier.createTranscriptFromTxt(
        file: _pickedFile!,
        patientId: widget.patientId,
      );
      if (saved != null && mounted) Navigator.of(context).pop(saved);
      return;
    }

    final trimmed = _text.text.trim();
    if (trimmed.isEmpty) {
      setState(
        () => _validationError = 'Paste the transcript text or choose a .txt file.',
      );
      return;
    }
    setState(() => _validationError = null);
    final saved = await notifier.createTranscript(
      text: trimmed,
      patientId: widget.patientId,
    );
    if (saved != null && mounted) Navigator.of(context).pop(saved);
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(patientMemoriesControllerProvider);
    final pad = horizontalPaddingFor(windowClassOf(context));

    return Scaffold(
      appBar: AppBar(title: const Text('Save consultation transcript')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: EdgeInsets.all(pad),
          child: ContentWidth(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (_validationError != null || state.error != null) ...[
                  NoticeBanner(
                    text: _validationError ?? state.error!.message,
                    variant: NoticeBannerVariant.disclaimer,
                  ),
                  const SizedBox(height: MemoraSpacing.md),
                ],
                AppButton(
                  label: _pickedFile == null
                      ? 'Choose a .txt file'
                      : 'Selected: ${_pickedFile!.name}',
                  variant: AppButtonVariant.secondary,
                  icon: AppIconName.transcript,
                  expand: true,
                  onPressed: state.busy ? null : _pickFile,
                ),
                if (_pickedFile != null) ...[
                  const SizedBox(height: MemoraSpacing.xs),
                  AppButton(
                    label: 'Remove selected file and paste text instead',
                    variant: AppButtonVariant.text,
                    onPressed: () => setState(() => _pickedFile = null),
                  ),
                ] else ...[
                  const SizedBox(height: MemoraSpacing.md),
                  AppTextField(
                    label: 'Or paste transcript text',
                    controller: _text,
                    hintText: 'Paste the text from your doctor visit...',
                    maxLines: 10,
                  ),
                ],
                const SizedBox(height: MemoraSpacing.xl),
                AppButton(
                  label: state.busy ? 'Saving...' : 'Save',
                  expand: true,
                  onPressed: state.busy ? null : _save,
                ),
                const SizedBox(height: MemoraSpacing.xs),
                AppButton(
                  label: 'Cancel',
                  variant: AppButtonVariant.text,
                  expand: true,
                  onPressed: state.busy ? null : () => Navigator.of(context).pop(),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// S-12 Care Note editor for linked Doctors (FR-M3-14, FR-M3-20).
class CareNoteEditorScreen extends ConsumerStatefulWidget {
  const new({required this.patientId, super.key, this.existing});

  final String patientId;
  final MemoryItem? existing;

  @override
  ConsumerState<CareNoteEditorScreen> createState() => _CareNoteEditorScreenState();
}

class _CareNoteEditorScreenState extends ConsumerState<CareNoteEditorScreen> {
  late final TextEditingController _text = TextEditingController(
    text: widget.existing?.text ?? '',
  );
  String? _validationError;

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  /// Validates non-empty text and creates or updates the doctor's care note.
  Future<void> _save() async {
    final trimmed = _text.text.trim();
    if (trimmed.isEmpty) {
      setState(() => _validationError = 'Enter the care note text before saving.');
      return;
    }
    setState(() => _validationError = null);

    final notifier = ref.read(patientMemoriesControllerProvider.notifier);
    final saved = widget.existing == null
        ? await notifier.createCareNote(
            patientId: widget.patientId,
            text: trimmed,
          )
        : await notifier.updateMemory(
            memoryId: widget.existing!.memoryId,
            text: trimmed,
          );
    if (saved != null && mounted) Navigator.of(context).pop(saved);
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(patientMemoriesControllerProvider);
    final pad = horizontalPaddingFor(windowClassOf(context));
    final isEdit = widget.existing != null;

    return Scaffold(
      appBar: AppBar(title: Text(isEdit ? 'Edit care note' : 'New care note')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: EdgeInsets.all(pad),
          child: ContentWidth(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (_validationError != null || state.error != null) ...[
                  NoticeBanner(
                    text: _validationError ?? state.error!.message,
                    variant: NoticeBannerVariant.disclaimer,
                  ),
                  const SizedBox(height: MemoraSpacing.md),
                ],
                AppTextField(
                  label: 'Care note',
                  controller: _text,
                  hintText: 'Consultation instructions or care notes...',
                  maxLines: 8,
                ),
                const SizedBox(height: MemoraSpacing.xl),
                AppButton(
                  label: state.busy ? 'Saving...' : 'Save',
                  expand: true,
                  onPressed: state.busy ? null : _save,
                ),
                const SizedBox(height: MemoraSpacing.xs),
                AppButton(
                  label: 'Cancel',
                  variant: AppButtonVariant.text,
                  expand: true,
                  onPressed: state.busy ? null : () => Navigator.of(context).pop(),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Voice note transcript editor allowing a Patient to fix a wrong transcription (FR-M3-19).
class VoiceTranscriptEditorScreen extends ConsumerStatefulWidget {
  const new({required this.existing, super.key});

  final MemoryItem existing;

  @override
  ConsumerState<VoiceTranscriptEditorScreen> createState() =>
      _VoiceTranscriptEditorScreenState();
}

class _VoiceTranscriptEditorScreenState
    extends ConsumerState<VoiceTranscriptEditorScreen> {
  late final TextEditingController _transcript = TextEditingController(
    text: widget.existing.transcript ?? '',
  );
  String? _validationError;

  @override
  void dispose() {
    _transcript.dispose();
    super.dispose();
  }

  /// Validates non-empty text and saves the edited voice transcript.
  Future<void> _save() async {
    final trimmed = _transcript.text.trim();
    if (trimmed.isEmpty) {
      setState(() => _validationError = 'Enter the transcript text before saving.');
      return;
    }
    setState(() => _validationError = null);
    final updated = await ref
        .read(patientMemoriesControllerProvider.notifier)
        .updateMemory(
          memoryId: widget.existing.memoryId,
          transcript: trimmed,
        );
    if (updated != null && mounted) {
      Navigator.of(context).pop(updated);
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(patientMemoriesControllerProvider);
    final pad = horizontalPaddingFor(windowClassOf(context));

    return Scaffold(
      appBar: AppBar(title: const Text('Edit voice transcript')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: EdgeInsets.all(pad),
          child: ContentWidth(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (_validationError != null || state.error != null) ...[
                  NoticeBanner(
                    text: _validationError ?? state.error!.message,
                    variant: NoticeBannerVariant.disclaimer,
                  ),
                  const SizedBox(height: MemoraSpacing.md),
                ],
                AppTextField(
                  label: 'Recognized transcript',
                  controller: _transcript,
                  maxLines: 8,
                ),
                const SizedBox(height: MemoraSpacing.xl),
                AppButton(
                  label: state.busy ? 'Saving...' : 'Save',
                  expand: true,
                  onPressed: state.busy ? null : _save,
                ),
                const SizedBox(height: MemoraSpacing.xs),
                AppButton(
                  label: 'Cancel',
                  variant: AppButtonVariant.text,
                  expand: true,
                  onPressed: state.busy ? null : () => Navigator.of(context).pop(),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
