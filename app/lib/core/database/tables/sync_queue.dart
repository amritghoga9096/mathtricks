import 'package:drift/drift.dart';

/// Client-side pending sync queue — mirrors the server contract
/// (POST /api/v1/sync/events, DATABASE_SCHEMA §9.1) per
/// OFFLINE_SYNC_DESIGN §4.
///
/// `event_id` is the client-generated idempotency key: the server
/// deduplicates on it, so re-draining this queue is always safe.
class SyncQueue extends Table {
  /// Client UUID — idempotency key shared with the server.
  TextColumn get eventId => text()();

  /// ATTEMPT | PROGRESS | PREFERENCE | ANALYTIC.
  TextColumn get type => text()();

  /// JSON-encoded type-specific payload.
  TextColumn get payload => text()();

  /// Per-device monotonic ordering (OFFLINE_SYNC_DESIGN §4).
  IntColumn get seq => integer()();

  /// pending | in_flight | acked | rejected (§4).
  TextColumn get status =>
      text().withDefault(const Constant('pending'))();

  /// Retry counter for backoff (§5).
  IntColumn get attempts => integer().withDefault(const Constant(0))();

  /// Quarantine reason for status=rejected (never retried blindly).
  TextColumn get lastError => text().nullable()();

  /// When the action actually happened offline (server audits it,
  /// never uses it for reward/streak decisions — server time wins).
  DateTimeColumn get clientTimestamp => dateTime().nullable()();

  DateTimeColumn get createdAt =>
      dateTime().withDefault(currentDateAndTime)();

  @override
  Set<Column> get primaryKey => {eventId};
}
