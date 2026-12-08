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

/// Device wrapper around microphone recording (PRD §4.1, NFR-PORT-02, FR-M3-03..05).
abstract interface class AudioRecorderService {
  Future<bool> hasPermission();
  Future<void> startRecording();
  Future<RecordedClip?> stopRecording();
  Future<void> cancelRecording();
  Stream<double> get levelStream;
  Future<void> dispose();
}

/// Device wrapper around audio playback (PRD §4.1, NFR-PORT-02, FR-M3-06).
abstract interface class AudioPlayerService {
  Stream<bool> get isPlayingStream;
  Future<void> playBytes(Uint8List bytes, {String extension = 'm4a'});
  Future<void> stop();
  Future<void> dispose();
}

/// Riverpod factory provider for creating [AudioRecorderService] instances.
final Provider<AudioRecorderService Function()> audioRecorderFactoryProvider =
    Provider<AudioRecorderService Function()>(
      (_) => DeviceAudioRecorderService.new,
    );

/// Riverpod factory provider for creating [AudioPlayerService] instances.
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
    final dir = await getTemporaryDirectory();
    final path =
        '${dir.path}/memora_rec_${DateTime.now().millisecondsSinceEpoch}.m4a';
    _activePath = path;
    _startedAt = DateTime.now();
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
    await stop();
    final dir = await getTemporaryDirectory();
    final path =
        '${dir.path}/memora_play_${DateTime.now().millisecondsSinceEpoch}.$extension';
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
