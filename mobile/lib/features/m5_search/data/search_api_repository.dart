import 'package:dio/dio.dart';
import 'package:memora/core/device/audio_services.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/features/m5_search/domain/search_models.dart';

/// Dio implementation of [SearchRepository] calling `/api/v1/search` and `/api/v1/search/voice`.
class SearchApiRepository implements SearchRepository {
  const new({required this.dio});
  final Dio dio;

  /// `POST /api/v1/search` — runs semantic/keyword search or item-location lookup.
  @override
  Future<SearchOutcome> search(String queryText) {
    return _guard(() async {
      final res = await dio.post<Map<String, Object?>>(
        '/api/v1/search',
        data: {'text': queryText.trim()},
      );
      return SearchOutcome.fromJson(res.data!);
    });
  }

  /// `POST /api/v1/search/voice` — uploads a recorded `.m4a` clip for speech-to-text transcription.
  @override
  Future<String> recognizeVoiceQuery(RecordedClip clip) {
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
        '/api/v1/search/voice',
        data: form,
      );
      return (res.data?['recognized_text'] as String?) ?? '';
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
