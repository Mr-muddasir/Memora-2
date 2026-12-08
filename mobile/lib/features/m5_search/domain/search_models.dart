import 'package:memora/core/device/audio_services.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/features/m3_memories/domain/memory_models.dart';

/// Discriminator for the four response shapes returned by `POST /api/v1/search`:
/// - `results`: ranked list of matching memory passages
/// - `empty`: no matching memories found
/// - `itemAnswer`: structured "where was my item last seen" answer + earlier sightings
/// - `itemNotFound`: no photo of the requested item, optionally with related text hits
enum SearchResultKind { results, empty, itemAnswer, itemNotFound }

/// A single ranked memory match returned for a general text/voice search query.
class RankedMemoryHit {
  const new({
    required this.memoryId,
    required this.kind,
    required this.createdAt,
    required this.score,
    required this.matchingPassage,
    required this.passagePosition,
    required this.authorName,
    required this.authorRole,
    this.placeLabel,
  });

  factory fromJson(Map<String, Object?> json) {
    return RankedMemoryHit(
      memoryId: json['memory_id']! as String,
      kind: MemoryKind.fromWire(json['type']! as String),
      createdAt: DateTime.parse(json['created_at']! as String),
      score: (json['score']! as num).toDouble(),
      matchingPassage: (json['matching_passage'] as String?) ?? '',
      passagePosition: (json['passage_position'] as num?)?.toInt() ?? 0,
      authorName: (json['author_name'] as String?) ?? '',
      authorRole: _parseRole((json['author_role'] as String?) ?? 'patient'),
      placeLabel: json['place_label'] as String?,
    );
  }

  final String memoryId;
  final MemoryKind kind;
  final DateTime createdAt;
  final double score;
  final String matchingPassage;
  final int passagePosition;
  final String authorName;
  final UserRole authorRole;
  final String? placeLabel;

  static UserRole _parseRole(String raw) => switch (raw) {
        'doctor' => UserRole.doctor,
        'caretaker' => UserRole.caretaker,
        _ => UserRole.patient,
      };
}

/// Recorded sighting of a tracked item (e.g. keys, glasses) within a memory.
class ItemSighting {
  const new({
    required this.itemId,
    required this.memoryId,
    required this.itemName,
    required this.itemKey,
    required this.placeLabel,
    required this.sightedAt,
    required this.origin,
    this.confidence,
  });

  factory fromJson(Map<String, Object?> json) {
    return ItemSighting(
      itemId: json['item_id']! as String,
      memoryId: json['memory_id']! as String,
      itemName: json['item_name']! as String,
      itemKey: json['item_key']! as String,
      placeLabel: (json['place_label'] as String?) ?? 'No place entered',
      sightedAt: DateTime.parse(json['sighted_at']! as String),
      origin: (json['origin'] as String?) ?? 'detected',
      confidence: (json['confidence'] as num?)?.toDouble(),
    );
  }

  final String itemId;
  final String memoryId;
  final String itemName;
  final String itemKey;
  final String placeLabel;
  final DateTime sightedAt;
  final String origin;
  final double? confidence;
}

/// Parsed search response covering ranked memories or an item-location answer.
class SearchOutcome {
  const new({
    required this.kind,
    required this.query,
    this.message,
    this.items = const [],
    this.itemName,
    this.statement,
    this.latestSighting,
    this.earlierSightings = const [],
  });

  factory fromJson(Map<String, Object?> json) {
    final rawItems = (json['items'] as List<Object?>?) ?? const [];
    final rawEarlier = (json['earlier'] as List<Object?>?) ?? const [];
    final latestJson = json['latest'];

    return SearchOutcome(
      kind: _parseKind(json['kind']! as String),
      query: (json['query'] as String?) ?? '',
      message: json['message'] as String?,
      items: rawItems
          .whereType<Map<String, Object?>>()
          .map(RankedMemoryHit.fromJson)
          .toList(),
      itemName: json['item_name'] as String?,
      statement: json['statement'] as String?,
      latestSighting: latestJson is Map<String, Object?>
          ? ItemSighting.fromJson(latestJson)
          : null,
      earlierSightings: rawEarlier
          .whereType<Map<String, Object?>>()
          .map(ItemSighting.fromJson)
          .toList(),
    );
  }

  final SearchResultKind kind;
  final String query;
  final String? message;
  final List<RankedMemoryHit> items;
  final String? itemName;
  final String? statement;
  final ItemSighting? latestSighting;
  final List<ItemSighting> earlierSightings;

  static SearchResultKind _parseKind(String raw) => switch (raw) {
        'results' => SearchResultKind.results,
        'item_answer' => SearchResultKind.itemAnswer,
        'item_not_found' => SearchResultKind.itemNotFound,
        _ => SearchResultKind.empty,
      };
}

/// Contract for running text/voice searches and transcribing spoken queries.
abstract interface class SearchRepository {
  Future<SearchOutcome> search(String queryText);
  Future<String> recognizeVoiceQuery(RecordedClip clip);
}
