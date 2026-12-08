import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:file_picker/file_picker.dart';
import 'package:memora/core/device/audio_services.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/features/m3_memories/domain/memory_models.dart';

/// [TxtFilePickerService] implementation using `file_picker` for `.txt` transcript uploads.
class DeviceTxtFilePickerService implements TxtFilePickerService {
  const new();

  @override
  Future<PickedTxtFile?> pickTxtFile() async {
    final files = await FilePicker.pickFiles(
      type: FileType.custom,
      allowedExtensions: const ['txt'],
    );
    final file = files.firstOrNull;
    if (file == null) return null;
    final bytes = await file.xFile.readAsBytes();
    return PickedTxtFile(name: file.name, bytes: bytes);
  }
}

/// Dio implementation of [MemoryRepository] talking to `/api/v1/memories` and `/api/v1/patients/{id}/memories`.
class MemoryApiRepository implements MemoryRepository {
  const new({required this.dio});
  final Dio dio;

  /// `POST /api/v1/memories/text` — saves a plain text note.
  @override
  Future<MemoryItem> createTextNote(String text) {
    return _guard(() async {
      final res = await dio.post<Map<String, Object?>>(
        '/api/v1/memories/text',
        data: {'text': text},
      );
      return MemoryItem.fromJson(res.data!);
    });
  }

  /// `POST /api/v1/memories/voice` — uploads an `.m4a` recording as multipart form data.
  @override
  Future<MemoryItem> createVoiceNote(RecordedClip clip) {
    return _guard(() async {
      final form = FormData.fromMap({
        'file': MultipartFile.fromBytes(
          clip.bytes,
          filename: clip.fileName,
          contentType: DioMediaType('audio', 'mp4'),
        ),
        'duration_s': clip.durationSeconds.toStringAsFixed(2),
      });
      final res = await dio.post<Map<String, Object?>>(
        '/api/v1/memories/voice',
        data: form,
      );
      return MemoryItem.fromJson(res.data!);
    });
  }

  /// `GET /api/v1/memories/{id}/audio` — downloads raw audio bytes for playback.
  @override
  Future<Uint8List> fetchVoiceAudio(String memoryId) {
    return _guard(() async {
      final res = await dio.get<List<int>>(
        '/api/v1/memories/$memoryId/audio',
        options: Options(responseType: ResponseType.bytes),
      );
      return Uint8List.fromList(res.data ?? const []);
    });
  }

  /// `POST /api/v1/memories/transcript` — saves a pasted consultation transcript (optionally for a linked patient).
  @override
  Future<MemoryItem> createTranscript({required String text, String? patientId}) {
    return _guard(() async {
      final payload = <String, Object?>{'text': text};
      if (patientId != null) payload['patient_id'] = patientId;
      final res = await dio.post<Map<String, Object?>>(
        '/api/v1/memories/transcript',
        data: payload,
      );
      return MemoryItem.fromJson(res.data!);
    });
  }

  /// `POST /api/v1/memories/transcript` — uploads a `.txt` file as multipart form data.
  @override
  Future<MemoryItem> createTranscriptFromTxt({
    required PickedTxtFile file,
    String? patientId,
  }) {
    return _guard(() async {
      final map = <String, Object?>{
        'file': MultipartFile.fromBytes(
          file.bytes,
          filename: file.name,
          contentType: DioMediaType('text', 'plain'),
        ),
      };
      if (patientId != null) map['patient_id'] = patientId;
      final res = await dio.post<Map<String, Object?>>(
        '/api/v1/memories/transcript',
        data: FormData.fromMap(map),
      );
      return MemoryItem.fromJson(res.data!);
    });
  }

  /// `POST /api/v1/memories/care-note` — doctor creates a care note for a linked patient.
  @override
  Future<MemoryItem> createCareNote({
    required String patientId,
    required String text,
  }) {
    return _guard(() async {
      final res = await dio.post<Map<String, Object?>>(
        '/api/v1/memories/care-note',
        data: {'patient_id': patientId, 'text': text},
      );
      return MemoryItem.fromJson(res.data!);
    });
  }

  /// `GET /api/v1/patients/{id}/memories` — cursor-paginated list with optional type, date, and item filters.
  @override
  Future<MemoryPage> listPatientMemories({
    required String patientId,
    MemoryFilter filter = const MemoryFilter(),
    String? cursor,
    int limit = 20,
  }) {
    return _guard(() async {
      final params = <String, Object?>{'limit': limit};
      if (filter.kind != null) params['type'] = filter.kind!.wireValue;
      if (filter.dateFrom != null) {
        params['date_from'] = filter.dateFrom!.toUtc().toIso8601String();
      }
      if (filter.dateTo != null) {
        params['date_to'] = filter.dateTo!.toUtc().toIso8601String();
      }
      if (filter.itemName != null && filter.itemName!.trim().isNotEmpty) {
        params['item'] = filter.itemName!.trim();
      }
      if (cursor != null) params['cursor'] = cursor;

      final res = await dio.get<Map<String, Object?>>(
        '/api/v1/patients/$patientId/memories',
        queryParameters: params,
      );
      final body = res.data!;
      final rawItems = (body['items'] as List<Object?>?) ?? const [];
      return MemoryPage(
        items: rawItems
            .whereType<Map<String, Object?>>()
            .map(MemoryItem.fromJson)
            .toList(),
        nextCursor: body['next_cursor'] as String?,
      );
    });
  }

  /// `GET /api/v1/memories/{id}` — fetches a single memory's full details and current status.
  @override
  Future<MemoryItem> getMemory(String memoryId) {
    return _guard(() async {
      final res = await dio.get<Map<String, Object?>>('/api/v1/memories/$memoryId');
      return MemoryItem.fromJson(res.data!);
    });
  }

  /// `PATCH /api/v1/memories/{id}` — updates editable note text or voice transcript.
  @override
  Future<MemoryItem> updateMemory({
    required String memoryId,
    String? text,
    String? transcript,
  }) {
    return _guard(() async {
      final payload = <String, Object?>{};
      if (text != null) payload['text'] = text;
      if (transcript != null) payload['transcript'] = transcript;
      final res = await dio.patch<Map<String, Object?>>(
        '/api/v1/memories/$memoryId',
        data: payload,
      );
      return MemoryItem.fromJson(res.data!);
    });
  }

  /// `POST /api/v1/memories/{id}/retry` — re-queues a failed background processing job.
  @override
  Future<MemoryItem> retryMemory(String memoryId) {
    return _guard(() async {
      final res = await dio.post<Map<String, Object?>>(
        '/api/v1/memories/$memoryId/retry',
      );
      return MemoryItem.fromJson(res.data!);
    });
  }

  /// `DELETE /api/v1/memories/{id}` — permanently deletes a memory and its search index entries.
  @override
  Future<void> deleteMemory(String memoryId) {
    return _guard(() async {
      await dio.delete<Object?>('/api/v1/memories/$memoryId');
    });
  }

  Future<T> _guard<T>(Future<T> Function() fn) async {
    try {
      return await fn();
    } on DioException catch (err) {
      throw mapDioException(err);
    }
  }
}
