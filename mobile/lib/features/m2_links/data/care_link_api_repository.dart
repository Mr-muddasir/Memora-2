import 'package:dio/dio.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/features/m2_links/domain/care_link_models.dart';

/// Dio implementation of [CareLinkRepository] talking to `/api/v1/links`.
class CareLinkApiRepository implements CareLinkRepository {
  const new({required this._dio});
  final Dio _dio;

  /// `GET /api/v1/links` — lists all care links (pending, active, ended) for the signed-in user.
  @override
  Future<List<CareLinkItem>> listLinks() {
    return _guard(() async {
      final res = await _dio.get<List<Object?>>('/api/v1/links');
      final raw = res.data ?? const [];
      return raw
          .whereType<Map<String, Object?>>()
          .map(CareLinkItem.fromJson)
          .toList();
    });
  }

  /// `POST /api/v1/links` — doctor/caretaker sends a link request to a patient's email.
  @override
  Future<String> sendRequest(String patientEmail) {
    return _guard(() async {
      final res = await _dio.post<Map<String, Object?>>(
        '/api/v1/links',
        data: {'patient_email': patientEmail.trim()},
      );
      return (res.data?['message'] as String?) ??
          'If this email address belongs to a Patient account, the request was sent.';
    });
  }

  /// `POST /api/v1/links/{id}/accept` — patient accepts a pending care link.
  @override
  Future<CareLinkItem> accept(String linkId) => _postAction(linkId, 'accept');

  /// `POST /api/v1/links/{id}/decline` — patient declines a pending care link.
  @override
  Future<CareLinkItem> decline(String linkId) => _postAction(linkId, 'decline');

  /// `POST /api/v1/links/{id}/end` — either party ends an active link or cancels a pending one.
  @override
  Future<CareLinkItem> endOrCancel(String linkId) => _postAction(linkId, 'end');

  Future<CareLinkItem> _postAction(String linkId, String action) {
    return _guard(() async {
      final res = await _dio.post<Map<String, Object?>>('/api/v1/links/$linkId/$action');
      return CareLinkItem.fromJson(res.data!);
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
