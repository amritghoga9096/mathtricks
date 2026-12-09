import 'dart:async';
import 'dart:convert';
import 'dart:math';

import 'package:drift/drift.dart';
import 'package:flutter/foundation.dart';

import 'package:mathtricks_app/core/database/app_database.dart';
import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/core/storage/token_storage.dart';
import 'package:mathtricks_app/core/sync/sync_transport.dart';
import 'package:mathtricks_app/core/utils/uuid.dart';

/// Client sync engine (OFFLINE_SYNC_DESIGN §5, D-047).
///
/// - enqueue: append-only queue (SQLite — survives restarts)
/// - drain: single-flight, capped batches, per-event results
///   (processed/duplicate → delete · rejected → quarantine + reason)
/// - exponential backoff with jitter on failures (1s → 2s → … cap 5min)
/// - triggers: app start/resume, after-practice, manual ("Sync now")
/// - GET /sync/changes → apply watermark + last_sync_at (D-048 MVP)
///
/// `isOnline` reflects the last drain outcome — an approximation until
/// connectivity_plus becomes verifiable (D-040/D-048).
class SyncEngine extends ChangeNotifier {
  SyncEngine({required this.db, required this.transport, this.storage});

  final AppDatabase db;
  final SyncTransport transport;

  /// Source of the tenant stamped on each queued event (D-110). Optional so
  /// unit tests that never touch tenancy can keep constructing an engine
  /// without one; a null storage means "platform", the narrower view.
  final TokenStorage? storage;

  static const _batchLimit = 50;
  static const _prefDevice = 'device_id';
  static const _prefSeq = 'next_seq';
  static const _prefWatermark = 'last_watermark';
  static const _prefLastSync = 'last_sync_at';

  bool syncing = false;
  bool? _lastOnline;
  int _failures = 0;
  DateTime? _nextAttempt;
  DateTime? lastSyncAt;
  int pendingCount = 0;

  bool? get isOnline => _lastOnline;
  int get failures => _failures;

  /// Backoff gate — [drain] is a no-op until this passes (unless
  /// forced by a manual sync).
  bool get canAttempt =>
      _nextAttempt == null || !DateTime.now().isBefore(_nextAttempt!);

  // -------------------------------------------------------------------------
  // Queue
  // -------------------------------------------------------------------------

  /// Append one event and attempt an immediate drain (cheap when
  /// online; the backoff gate tames offline spam).
  Future<void> enqueue({
    required String type,
    required Map<String, dynamic> payload,
    String? clientTimestamp,
  }) async {
    final seq = await _nextSeq();
    // Stamp the tenant the event happened in (D-110). Read here, at enqueue
    // time, on purpose: the user may switch tenant before this row drains, and
    // the event still belongs to the tenant it was produced in.
    final org = await storage?.readActiveOrg();
    await db.into(db.syncQueue).insert(
          SyncQueueCompanion.insert(
            eventId: newUuidV4(),
            type: type,
            payload: jsonEncode(payload),
            seq: seq,
            organizationId: Value(org),
            clientTimestamp: Value(
              clientTimestamp != null
                  ? DateTime.parse(clientTimestamp).toUtc()
                  : DateTime.now().toUtc(),
            ),
          ),
        );
    await loadStatus();
    unawaited(drain());
  }

  // -------------------------------------------------------------------------
  // Drain
  // -------------------------------------------------------------------------

  Future<void> drain({bool force = false}) async {
    if (syncing) return; // single-flight (§5)
    if (!force && !canAttempt) return;
    syncing = true;
    notifyListeners();

    try {
      // crash recovery: anything left in_flight goes back to pending
      await (db.update(db.syncQueue)
            ..where((t) => t.status.equals('in_flight')))
          .write(const SyncQueueCompanion(status: Value('pending')));

      final rows = await (db.select(db.syncQueue)
            ..where((t) => t.status.equals('pending'))
            ..orderBy([(t) => OrderingTerm.asc(t.seq)])
            ..limit(_batchLimit))
          .get();

      if (rows.isNotEmpty) {
        final deviceId = await _deviceId();
        // One POST per tenant present in this batch (D-110). Normally that is
        // a single group; it splits only when the user switched tenant with
        // work still queued, and each half must resolve against the tenant it
        // was produced in. Posting them together would mean one of the two
        // halves gets `not_found`, which is quarantined and never retried.
        final groups = <String?, List<SyncQueueData>>{};
        for (final row in rows) {
          groups.putIfAbsent(row.organizationId, () => []).add(row);
        }
        for (final entry in groups.entries) {
          final events = [
            for (final row in entry.value)
              {
                'event_id': row.eventId.toString(),
                'type': row.type,
                'seq': row.seq,
                'client_timestamp':
                    row.clientTimestamp?.toUtc().toIso8601String(),
                'payload': jsonDecode(row.payload),
              },
          ];
          final body = await transport.postEvents(
            events,
            deviceId,
            organizationId: entry.key,
          );
          await _applyResults(entry.value, body['results']);
        }
      }

      final since = await _pref(_prefWatermark);
      final changes = await transport.getChanges(since);
      await _applyChanges(changes);

      _failures = 0;
      _nextAttempt = null;
      _lastOnline = true;
    } on AppException catch (error) {
      if (error.code == 'network') {
        _markOffline();
      } else {
        _backoff();
      }
    } catch (_) {
      // unexpected — treat like a retryable failure, never crash the app
      _backoff();
    } finally {
      syncing = false;
      await loadStatus();
      notifyListeners();
    }
  }

  Future<void> _applyResults(
    List<SyncQueueData> rows,
    dynamic rawResults,
  ) async {
    if (rawResults is! List) return;
    final byEvent = <String, Map<String, dynamic>>{};
    for (final item in rawResults) {
      if (item is Map<String, dynamic> && item['event_id'] is String) {
        byEvent[item['event_id'] as String] = item;
      }
    }

    for (final row in rows) {
      final result = byEvent[row.eventId.toString()];
      if (result == null) continue; // not reported → stays pending
      final status = result['status'];
      if (status == 'processed' || status == 'duplicate') {
        await (db.delete(db.syncQueue)
              ..where((t) => t.eventId.equals(row.eventId)))
            .go();
      } else if (status == 'rejected' || status == 'quarantined') {
        // quarantine: never blindly retried (§5)
        await (db.update(db.syncQueue)
              ..where((t) => t.eventId.equals(row.eventId)))
            .write(SyncQueueCompanion(
          status: const Value('rejected'),
          lastError: Value(
            '${result['reason'] ?? status}',
          ),
        ));
      }
    }

    await _markSyncedLocalSessions();
  }

  /// A local (offline) session is confirmed once none of its ATTEMPT
  /// events remain in the queue.
  Future<void> _markSyncedLocalSessions() async {
    final remaining = await (db.select(db.syncQueue)
          ..where((t) => t.status.isIn(['pending', 'in_flight'])))
        .get();
    final openBlobs = [for (final row in remaining) row.payload];

    final locals = await (db.select(db.localSessions)
          ..where((t) => t.status.equals('completed')))
        .get();
    for (final session in locals) {
      final stillQueued =
          openBlobs.any((blob) => blob.contains(session.id));
      if (!stillQueued) {
        await (db.update(db.localSessions)
              ..where((t) => t.id.equals(session.id)))
            .write(const LocalSessionsCompanion(status: Value('synced')));
      }
    }
  }

  Future<void> _applyChanges(Map<String, dynamic> changes) async {
    final watermark = (changes['watermark'] as String?) ??
        changes['server_time'] as String?;
    if (watermark != null) {
      await _setPref(_prefWatermark, watermark);
    }
    await _setPref(
      _prefLastSync,
      DateTime.now().toUtc().toIso8601String(),
    );
  }

  // -------------------------------------------------------------------------
  // Status surface (§9)
  // -------------------------------------------------------------------------

  Future<void> loadStatus() async {
    pendingCount = await (db.select(db.syncQueue)
          ..where((t) => t.status.isIn(['pending', 'in_flight'])))
        .get()
        .then((rows) => rows.length);
    final raw = await _pref(_prefLastSync);
    lastSyncAt = raw == null ? null : DateTime.tryParse(raw);
    notifyListeners();
  }

  /// Manual "Sync now" — bypasses the backoff gate.
  Future<void> syncNow() => drain(force: true);

  // -------------------------------------------------------------------------
  // Internals
  // -------------------------------------------------------------------------

  void _markOffline() {
    _lastOnline = false;
    _backoff();
  }

  void _backoff() {
    _failures += 1;
    _lastOnline = false;
    final seconds = min(300, 1 << min(_failures, 8)); // 1s…256s → cap 300
    final jitterMs = Random().nextInt(1000);
    _nextAttempt = DateTime.now().add(
      Duration(seconds: seconds, milliseconds: jitterMs),
    );
  }

  Future<int> _nextSeq() async {
    final raw = await _pref(_prefSeq);
    final next = (int.tryParse(raw ?? '') ?? 0) + 1;
    await _setPref(_prefSeq, '$next');
    return next;
  }

  Future<String> _deviceId() async {
    final existing = await _pref(_prefDevice);
    if (existing != null && existing.isNotEmpty) return existing;
    final generated = 'device-${newUuidV4()}';
    await _setPref(_prefDevice, generated);
    return generated;
  }

  Future<String?> _pref(String key) async {
    final row = await (db.select(db.appPrefs)
          ..where((t) => t.key.equals(key)))
        .getSingleOrNull();
    return row?.value;
  }

  Future<void> _setPref(String key, String value) async {
    await db.into(db.appPrefs).insert(
          AppPrefsCompanion.insert(key: key, value: value),
          mode: InsertMode.replace,
        );
  }
}
