import 'dart:typed_data';

import 'package:memora/core/device/audio_services.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/widgets/status_chip.dart';

/// All five memory types (FR-M3-15, DESIGN.md §6.2 icon meaning table).
enum MemoryKind {
  textNote('text_note', 'Text note', AppIconName.note),
  voiceNote('voice_note', 'Voice note', AppIconName.voice),
  photo('photo', 'Photograph', AppIconName.photo),
  consultationTranscript(
    'consultation_transcript',
    'Consultation transcript',
    AppIconName.transcript,
  ),
  careNote('care_note', 'Care note', AppIconName.careNote);

  new(this.wireValue, this.label, this.icon);

  final String wireValue;
  final String label;
  final AppIconName icon;

  /// True for doctor-created or clinical records (transcripts and care notes) that show author attribution.
  bool get isConsultationRecord =>
      this == MemoryKind.consultationTranscript || this == MemoryKind.careNote;

  /// Parses the backend wire string (`text_note`, `voice_note`, etc.) into [MemoryKind].
  static MemoryKind fromWire(String raw) => switch (raw) {
        'voice_note' => MemoryKind.voiceNote,
        'photo' => MemoryKind.photo,
        'consultation_transcript' => MemoryKind.consultationTranscript,
        'care_note' => MemoryKind.careNote,
        _ => MemoryKind.textNote,
      };
}

/// Full memory record (text note, voice note, photo, transcript, or care note).
class MemoryItem {
  const new({
    required this.memoryId,
    required this.ownerId,
    required this.authorId,
    required this.authorName,
    required this.authorRole,
    required this.kind,
    required this.status,
    required this.preview,
    required this.createdAt,
    required this.updatedAt,
    this.errorCode,
    this.text,
    this.transcript,
    this.hasAudio = false,
    this.durationSeconds,
    this.placeLabel,
    this.sightedAt,
  });

  factory fromJson(Map<String, Object?> json) {
    return MemoryItem(
      memoryId: json['memory_id']! as String,
      ownerId: json['owner_id']! as String,
      authorId: json['author_id']! as String,
      authorName: (json['author_name'] as String?) ?? '',
      authorRole: _parseRole(json['author_role']! as String),
      kind: MemoryKind.fromWire(json['type']! as String),
      status: _parseStatus(json['status']! as String),
      errorCode: json['error_code'] as String?,
      preview: (json['preview'] as String?) ?? '',
      text: json['text'] as String?,
      transcript: json['transcript'] as String?,
      hasAudio: (json['has_audio'] as bool?) ?? false,
      durationSeconds: (json['duration_s'] as num?)?.toDouble(),
      placeLabel: json['place_label'] as String?,
      sightedAt: json['sighted_at'] != null
          ? DateTime.parse(json['sighted_at']! as String)
          : null,
      createdAt: DateTime.parse(json['created_at']! as String),
      updatedAt: DateTime.parse(json['updated_at']! as String),
    );
  }

  final String memoryId;
  final String ownerId;
  final String authorId;
  final String authorName;
  final UserRole authorRole;
  final MemoryKind kind;
  final MemoryProcessingStatus status;
  final String? errorCode;
  final String preview;
  final String? text;
  final String? transcript;
  final bool hasAudio;
  final double? durationSeconds;
  final String? placeLabel;
  final DateTime? sightedAt;
  final DateTime createdAt;
  final DateTime updatedAt;

  /// FR-M3-19 & FR-M3-20: Patient edits own text note or voice transcript;
  /// Doctor edits own care note.
  bool canEdit({required String actorId, required UserRole actorRole}) {
    if (actorRole == UserRole.patient && actorId == ownerId) {
      return kind == MemoryKind.textNote || kind == MemoryKind.voiceNote;
    }
    if (actorRole == UserRole.doctor && actorId == authorId) {
      return kind == MemoryKind.careNote;
    }
    return false;
  }

  /// FR-M3-21: Patient deletes any own memory; Doctor deletes only own transcripts/care notes.
  bool canDelete({required String actorId, required UserRole actorRole}) {
    if (actorRole == UserRole.patient && actorId == ownerId) {
      return true;
    }
    if (actorRole == UserRole.doctor && actorId == authorId) {
      return kind.isConsultationRecord;
    }
    return false;
  }

  /// True if the signed-in user can retry a failed background transcription/indexing job.
  bool canRetry({required String actorId}) =>
      status == MemoryProcessingStatus.failed &&
      (actorId == ownerId || actorId == authorId);

  static UserRole _parseRole(String raw) => switch (raw) {
        'doctor' => UserRole.doctor,
        'caretaker' => UserRole.caretaker,
        _ => UserRole.patient,
      };

  static MemoryProcessingStatus _parseStatus(String raw) => switch (raw) {
        'ready' => MemoryProcessingStatus.ready,
        'failed' => MemoryProcessingStatus.failed,
        _ => MemoryProcessingStatus.processing,
      };
}

/// Filter criteria applied when listing a patient's memories (all active filters combine with AND).
class MemoryFilter {
  const new({
    this.kind,
    this.dateFrom,
    this.dateTo,
    this.itemName,
  });

  final MemoryKind? kind;
  final DateTime? dateFrom;
  final DateTime? dateTo;
  final String? itemName;

  bool get isActive =>
      kind != null ||
      dateFrom != null ||
      dateTo != null ||
      (itemName != null && itemName!.trim().isNotEmpty);

  MemoryFilter copyWith({
    MemoryKind? kind,
    DateTime? dateFrom,
    DateTime? dateTo,
    String? itemName,
    bool clearKind = false,
    bool clearDates = false,
    bool clearItem = false,
  }) {
    return MemoryFilter(
      kind: clearKind ? null : (kind ?? this.kind),
      dateFrom: clearDates ? null : (dateFrom ?? this.dateFrom),
      dateTo: clearDates ? null : (dateTo ?? this.dateTo),
      itemName: clearItem ? null : (itemName ?? this.itemName),
    );
  }
}

/// Cursor-paginated slice of [MemoryItem] records returned by the backend.
class MemoryPage {
  const new({required this.items, this.nextCursor});

  final List<MemoryItem> items;
  final String? nextCursor;
}

/// In-memory representation of a user-selected `.txt` transcript file.
class PickedTxtFile {
  const new({required this.name, required this.bytes});
  final String name;
  final Uint8List bytes;
}

/// Device wrapper around `.txt` file picking (PRD §4.1, NFR-PORT-02).
abstract interface class TxtFilePickerService {
  Future<PickedTxtFile?> pickTxtFile();
}

/// Contract for creating, listing, updating, retrying, and deleting memories.
abstract interface class MemoryRepository {
  Future<MemoryItem> createTextNote(String text);

  Future<MemoryItem> createVoiceNote(RecordedClip clip);

  Future<Uint8List> fetchVoiceAudio(String memoryId);

  Future<MemoryItem> createTranscript({required String text, String? patientId});

  Future<MemoryItem> createTranscriptFromTxt({
    required PickedTxtFile file,
    String? patientId,
  });

  Future<MemoryItem> createCareNote({
    required String patientId,
    required String text,
  });

  Future<MemoryPage> listPatientMemories({
    required String patientId,
    MemoryFilter filter = const MemoryFilter(),
    String? cursor,
    int limit = 20,
  });

  Future<MemoryItem> getMemory(String memoryId);

  Future<MemoryItem> updateMemory({
    required String memoryId,
    String? text,
    String? transcript,
  });

  Future<MemoryItem> retryMemory(String memoryId);

  Future<void> deleteMemory(String memoryId);
}
