import 'dart:async';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:just_audio/just_audio.dart';
import 'package:path_provider/path_provider.dart';
import 'package:record/record.dart';

/// Audio clip payload returned after stopping a microphone recording.
class RecordedClip {
  const new({
    required this.bytes,
    required this.fileName,
    required this.durationSeconds,
  });

  final Uint8List bytes;
  final String fileName;
  final double durationSeconds;
}

/// Abstract microphone recorder interface so screens/sheets can be tested with fakes.
abstract interface class AudioRecorderService {
  /// Checks (and prompts if needed) for OS microphone permission.
  Future<bool> hasPermission();

  /// Begins recording audio into a temporary `.m4a` file.
  Future<void> startRecording();

  /// Stops recording, reads the file into memory as [RecordedClip], and deletes the temp file.
  Future<RecordedClip?> stopRecording();

  /// Aborts an active recording and cleans up any temporary file.
  Future<void> cancelRecording();

  /// Emits normalized microphone loudness values (`0.05`..`1.0`) for waveform animation.
  Stream<double> get levelStream;

  /// Releases underlying native recorder resources.
  Future<void> dispose();
}

/// Abstract audio playback interface for playing downloaded voice memory bytes.
abstract interface class AudioPlayerService {
  /// Emits `true` while audio is actively playing, `false` when paused/stopped/completed.
  Stream<bool> get isPlayingStream;

  /// Writes [bytes] to a temp file and starts playback.
  Future<void> playBytes(Uint8List bytes, {String extension = 'm4a'});

  /// Stops playback and deletes any temporary playback file.
  Future<void> stop();

  /// Stops playback and releases native player resources.
  Future<void> dispose();
}

/// Riverpod factory provider for creating [AudioRecorderService] instances.
/// Tests override this provider to supply a fake recorder without hardware access.
final Provider<AudioRecorderService Function()> audioRecorderFactoryProvider =
    Provider<AudioRecorderService Function()>(
      (_) => DeviceAudioRecorderService.new,
    );

/// Riverpod factory provider for creating [AudioPlayerService] instances.
/// Tests override this provider to supply a fake player.
final Provider<AudioPlayerService Function()> audioPlayerFactoryProvider =
    Provider<AudioPlayerService Function()>(
      (_) => DeviceAudioPlayerService.new,
    );

/// Concrete [AudioRecorderService] backed by the `record` package using temp `.m4a` files.
class DeviceAudioRecorderService implements AudioRecorderService {
  new() : _recorder = AudioRecorder();

  final AudioRecorder _recorder;
  DateTime? _startedAt;
  String? _activePath;

  @override
  Future<bool> hasPermission() => _recorder.hasPermission();

  @override
  Future<void> startRecording() async {
    // Store the recording in the OS temp directory with a unique timestamped filename.
    final dir = await getTemporaryDirectory();
    final path =
        '${dir.path}/memora_rec_${DateTime.now().millisecondsSinceEpoch}.m4a';
    _activePath = path;
    _startedAt = DateTime.now();
    // 16 kHz mono AAC (.m4a) keeps voice files small while clear for speech-to-text.
    await _recorder.start(
      const RecordConfig(sampleRate: 16000, numChannels: 1),
      path: path,
    );
  }

  @override
  Future<RecordedClip?> stopRecording() async {
    final stoppedPath = await _recorder.stop();
    final path = stoppedPath ?? _activePath;
    final started = _startedAt;
    _activePath = null;
    _startedAt = null;
    if (path == null) return null;

    final file = File(path);
    if (!file.existsSync()) return null;
    // Load audio bytes into memory so we can upload via multipart and delete the temp file.
    final bytes = await file.readAsBytes();
    try {
      await file.delete();
    } on FileSystemException {
      // Best-effort cleanup of temp recording file.
    }
    final elapsed = started != null
        ? DateTime.now().difference(started).inMilliseconds / 1000.0
        : 1.0;
    return RecordedClip(
      bytes: bytes,
      fileName: 'recording.m4a',
      // Clamp to at least 0.2s so very short taps still report a positive duration.
      durationSeconds: elapsed < 0.2 ? 0.2 : elapsed,
    );
  }

  @override
  Future<void> cancelRecording() async {
    final path = _activePath;
    _activePath = null;
    _startedAt = null;
    await _recorder.cancel();
    if (path != null) {
      final f = File(path);
      if (f.existsSync()) {
        try {
          await f.delete();
        } on FileSystemException {
          // Ignore temp cleanup failure.
        }
      }
    }
  }

  @override
  Stream<double> get levelStream => _recorder
      .onAmplitudeChanged(const Duration(milliseconds: 120))
      // Convert dBFS (-50..0) into a normalized 0.05..1.0 bar height for the UI waveform.
      .map((amp) => ((amp.current + 50.0) / 50.0).clamp(0.05, 1.0));

  @override
  Future<void> dispose() => _recorder.dispose();
}

/// Concrete [AudioPlayerService] backed by `just_audio` for playing in-memory audio bytes.
class DeviceAudioPlayerService implements AudioPlayerService {
  new() : _player = AudioPlayer();

  final AudioPlayer _player;
  String? _tempPath;

  @override
  Stream<bool> get isPlayingStream => _player.playerStateStream.map(
    (s) => s.playing && s.processingState != ProcessingState.completed,
  );

  @override
  Future<void> playBytes(Uint8List bytes, {String extension = 'm4a'}) async {
    // Stop any previous playback and remove its temp file before starting a new clip.
    await stop();
    final dir = await getTemporaryDirectory();
    final path =
        '${dir.path}/memora_play_${DateTime.now().millisecondsSinceEpoch}.$extension';
    // just_audio plays from a file path, so write the downloaded bytes to a temp file first.
    final file = File(path);
    await file.writeAsBytes(bytes, flush: true);
    _tempPath = path;
    await _player.setFilePath(path);
    unawaited(_player.play());
  }

  @override
  Future<void> stop() async {
    await _player.stop();
    final old = _tempPath;
    _tempPath = null;
    if (old != null) {
      final f = File(old);
      if (f.existsSync()) {
        try {
          await f.delete();
        } on FileSystemException {
          // Ignore temp cleanup failure.
        }
      }
    }
  }

  @override
  Future<void> dispose() async {
    await stop();
    await _player.dispose();
  }
}
