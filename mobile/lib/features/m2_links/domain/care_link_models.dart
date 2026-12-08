import 'package:memora/core/routing/app_router.dart';

/// Lifecycle status of a patient–doctor or patient–caretaker care link:
/// `pending` (awaiting patient approval), `active` (access granted), `declined`, or `ended`.
enum CareLinkStatus { pending, active, declined, ended }

/// Care link record connecting a patient with a doctor or caretaker.
///
/// Includes who requested the link (`requesterRole`), current [status],
/// timestamps, and a plain-English [visibilitySummary] list explaining what
/// data the doctor/caretaker will be allowed to see once accepted.
class CareLinkItem {
  const new({
    required this.linkId,
    required this.patientId,
    required this.memberId,
    required this.patientName,
    required this.memberName,
    required this.requesterRole,
    required this.status,
    required this.requestedAt,
    required this.visibilitySummary,
    this.respondedAt,
    this.endedAt,
  });

  factory fromJson(Map<String, Object?> json) {
    final rawVis = json['visibility_summary'];
    final visibility = rawVis is List<Object?>
        ? rawVis.whereType<String>().toList()
        : const <String>[];

    return CareLinkItem(
      linkId: json['link_id']! as String,
      patientId: json['patient_id']! as String,
      memberId: json['member_id']! as String,
      patientName: (json['patient_name'] as String?) ?? '',
      memberName: (json['member_name'] as String?) ?? '',
      requesterRole: _parseRole(json['requester_role']! as String),
      status: _parseStatus(json['status']! as String),
      requestedAt: DateTime.parse(json['requested_at']! as String),
      respondedAt: json['responded_at'] != null
          ? DateTime.parse(json['responded_at']! as String)
          : null,
      endedAt: json['ended_at'] != null
          ? DateTime.parse(json['ended_at']! as String)
          : null,
      visibilitySummary: visibility,
    );
  }

  final String linkId;
  final String patientId;
  final String memberId;
  final String patientName;
  final String memberName;
  final UserRole requesterRole;
  final CareLinkStatus status;
  final DateTime requestedAt;
  final DateTime? respondedAt;
  final DateTime? endedAt;
  final List<String> visibilitySummary;

  static UserRole _parseRole(String raw) => switch (raw) {
        'doctor' => UserRole.doctor,
        'caretaker' => UserRole.caretaker,
        _ => UserRole.patient,
      };

  static CareLinkStatus _parseStatus(String raw) => switch (raw) {
        'active' => CareLinkStatus.active,
        'declined' => CareLinkStatus.declined,
        'ended' => CareLinkStatus.ended,
        _ => CareLinkStatus.pending,
      };
}

/// Contract for listing, requesting, accepting, declining, and ending care links.
abstract interface class CareLinkRepository {
  Future<List<CareLinkItem>> listLinks();
  Future<String> sendRequest(String patientEmail);
  Future<CareLinkItem> accept(String linkId);
  Future<CareLinkItem> decline(String linkId);
  Future<CareLinkItem> endOrCancel(String linkId);
}
