import 'dart:async';

import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/core/database/app_database.dart';
import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/core/storage/token_storage.dart';
import 'package:mathtricks_app/core/sync/sync_engine.dart';
import 'package:mathtricks_app/core/sync/sync_transport.dart';

/// In-memory transport — scripted responses, no network (D-047).
class FakeTransport implements SyncTransport {
  int postCalls = 0;
  int changesCalls = 0;
  bool failNetwork = false;
  String statusToReturn = 'processed';
  Map<String, dynamic> changes = const {
    'watermark': 'WM-1',
    'server_time': '2026-12-08T00:00:00+00:00',
  };

  /// When set, postEvents awaits this before responding (single-flight
  /// test).
  Completer<void>? gate;

  final List<List<Map<String, dynamic>>> batches = [];

  /// Tenant declared on each POST, in order (D-110).
  final List<String?> batchOrgs = [];

  /// Tenants whose batch the server refuses with 403 (D-111).
  final Set<String> forbiddenOrgs = <String>{};

  @override
  Future<Map<String, dynamic>> postEvents(
    List<Map<String, dynamic>> events,
    String deviceId, {
    String? organizationId,
  }) async {
    postCalls += 1; // count ATTEMPTS, not successes
    batchOrgs.add(organizationId);
    if (forbiddenOrgs.contains(organizationId)) {
      // The shape the server actually returns (see _batch_context): a whole
      // batch refused, not per-event results.
      throw const AppException(
        'forbidden',
        'You are not a member of this organization',
        statusCode: 403,
      );
    }
    if (failNetwork) {
      throw const AppException(
        'network',
        'Cannot reach the server. Check your connection.',
      );
    }
    batches.add(events);
    final gate = this.gate;
    if (gate != null) await gate.future;
    return {
      'results': [
        for (final event in events)
          {
            'event_id': event['event_id'],
            'status': statusToReturn,
            if (statusToReturn == 'rejected')
              'reason': 'invalid_payload',
          },
      ],
      'server_time': '2026-12-08T00:00:00+00:00',
    };
  }

  @override
  Future<Map<String, dynamic>> getChanges(String? since) async {
    if (failNetwork) {
      throw const AppException('network', 'Cannot reach the server.');
    }
    changesCalls += 1;
    return changes;
  }
}

void main() {
  _d110Tests();
  late AppDatabase db;
  late FakeTransport transport;
  late SyncEngine engine;

  setUp(() {
    db = AppDatabase(NativeDatabase.memory());
    transport = FakeTransport();
    engine = SyncEngine(db: db, transport: transport);
  });

  tearDown(() async {
    await db.close();
  });

  Future<int> queueLength() async {
    final rows = await db.select(db.syncQueue).get();
    return rows.length;
  }

  test('enqueue appends with monotonic seq and reports pending',
      () async {
    transport.failNetwork = true; // keep rows queued for stable asserts
    await engine.enqueue(type: 'ANALYTIC', payload: {'a': 1});
    await engine.enqueue(type: 'ANALYTIC', payload: {'a': 2});
    await pumpEventQueue();

    expect(engine.pendingCount, 2);
    final rows = await db.select(db.syncQueue).get();
    expect(rows.map((r) => r.seq), containsAll([1, 2]));
  });

  test('successful drain: queue emptied, watermark + lastSync saved',
      () async {
    await engine.enqueue(type: 'ANALYTIC', payload: {'a': 1});
    await pumpEventQueue(); // first opportunistic drain

    expect(await queueLength(), 0);
    expect(engine.isOnline, isTrue);
    expect(engine.lastSyncAt, isNotNull);

    final watermark = await db.select(db.appPrefs).get();
    final values = {for (final row in watermark) row.key: row.value};
    expect(values['last_watermark'], 'WM-1');
    expect(values['last_sync_at'], isNotNull);
  });

  test('network failure: queue kept, offline flag, backoff engaged',
      () async {
    transport.failNetwork = true;
    await engine.enqueue(type: 'ANALYTIC', payload: {'a': 1});
    await pumpEventQueue();

    // event survived the failed opportunistic drain
    expect(await queueLength(), 1);
    expect(engine.isOnline, isFalse);
    expect(engine.failures, greaterThanOrEqualTo(1));
    expect(engine.canAttempt, isFalse); // backoff gate closed

    // gated (non-forced) drain must NOT hit the transport
    final callsBefore = transport.postCalls;
    await engine.drain();
    expect(transport.postCalls, callsBefore);

    // manual sync bypasses the gate → transport actually called
    await engine.syncNow();
    expect(transport.postCalls, callsBefore + 1);
    expect(engine.failures, greaterThanOrEqualTo(2));
    expect(await queueLength(), 1); // still queued for the next try
  });

  test('rejected event is quarantined with its reason (never retried)',
      () async {
    transport.statusToReturn = 'rejected';
    await engine.enqueue(type: 'PREFERENCE', payload: {'timezone': 'X'});
    await pumpEventQueue();

    final rows = await db.select(db.syncQueue).get();
    expect(rows, hasLength(1));
    expect(rows.single.status, 'rejected');
    expect(rows.single.lastError, 'invalid_payload');
  });

  test('single-flight: concurrent drains hit the transport once',
      () async {
    transport.gate = Completer<void>();
    // enqueue's opportunistic drain becomes the in-flight "first" call
    // and parks on the gate inside postEvents.
    await engine.enqueue(type: 'ANALYTIC', payload: {'a': 1});
    await pumpEventQueue();
    expect(transport.postCalls, 1); // first call parked on the gate

    await engine.drain(force: true); // rejected: already syncing
    expect(transport.postCalls, 1);

    transport.gate!.complete();
    await pumpEventQueue(); // let the first drain finish

    expect(transport.postCalls, 1);
    expect(await queueLength(), 0);
  });

  test('processed local session becomes synced once its events drain',
      () async {
    // local offline session + a queued ATTEMPT that references it
    await db.into(db.localSessions).insert(
          LocalSessionsCompanion.insert(
            id: 'local-1',
            nodeId: 'node-1',
            status: const Value('completed'),
            totalQuestions: const Value(2),
          ),
        );
    await engine.enqueue(
      type: 'ATTEMPT',
      payload: {
        'session': {'id': 'local-1', 'mode': 'free', 'complete': true},
        'question_id': 'q1',
        'answer_raw': 'B',
      },
    );
    await pumpEventQueue();

    final rows = await db.select(db.localSessions).get();
    expect(rows.single.status, 'synced');
    expect(await queueLength(), 0);
  });
}

/// Minimal stand-in for the platform keystore — the engine only reads the
/// active tenant from it (D-110).
class _FakeTokenStorage implements TokenStorage {
  _FakeTokenStorage(this.org);

  String? org;

  @override
  Future<String?> readActiveOrg() async => org;

  @override
  Future<void> saveActiveOrg(String? organizationId) async => org = organizationId;

  @override
  Future<String?> readAccess() async => null;

  @override
  Future<String?> readRefresh() async => null;

  @override
  Future<void> saveTokens({
    required String accessToken,
    required String refreshToken,
  }) async {}

  @override
  Future<void> clear() async => org = null;

  // Any other member added to TokenStorage later must be handled here; the
  // analyzer will say so, which is the point of implementing the interface
  // rather than faking a narrower one.
}

void _d110Tests() {
  group('D-110 — queued events carry the tenant they were produced in', () {
    late AppDatabase db;
    late FakeTransport transport;

    setUp(() {
      db = AppDatabase(NativeDatabase.memory());
      transport = FakeTransport();
    });

    tearDown(() async {
      await db.close();
    });

    test('enqueue stamps the active tenant on the row', () async {
      final storage = _FakeTokenStorage('org-A');
      final engine = SyncEngine(db: db, transport: transport, storage: storage);
      transport.failNetwork = true; // keep the row queued

      await engine.enqueue(type: 'ATTEMPT', payload: {'x': 1});
      await pumpEventQueue();

      final rows = await db.select(db.syncQueue).get();
      expect(rows, hasLength(1));
      expect(rows.single.organizationId, 'org-A');
    });

    test('a later tenant switch does not relabel a queued event', () async {
      final storage = _FakeTokenStorage('org-A');
      final engine = SyncEngine(db: db, transport: transport, storage: storage);
      transport.failNetwork = true;

      await engine.enqueue(type: 'ATTEMPT', payload: {'x': 1});
      await pumpEventQueue();

      // The user switches to school B while the event is still queued.
      storage.org = 'org-B';
      transport.failNetwork = false;

      // The row itself must still say A: the event belongs to where it
      // happened, not to where the user happens to be now. Asserted on the
      // row rather than on what gets POSTed, because batchOrgs also records
      // the earlier network-failed attempt and would pass either way.
      final rows = await db.select(db.syncQueue).get();
      expect(rows.single.organizationId, 'org-A');

      await engine.drain(force: true);
      await pumpEventQueue();

      // ...and what goes out says A too, on the request that succeeds.
      expect(transport.batchOrgs.last, 'org-A');
    });

    test('a batch split by tenant posts once per tenant', () async {
      final storage = _FakeTokenStorage('org-A');
      final engine = SyncEngine(db: db, transport: transport, storage: storage);
      transport.failNetwork = true;

      await engine.enqueue(type: 'ATTEMPT', payload: {'x': 1});
      await pumpEventQueue();
      storage.org = 'org-B';
      await engine.enqueue(type: 'ATTEMPT', payload: {'x': 2});
      await pumpEventQueue();

      transport.failNetwork = false;
      await engine.drain(force: true);
      await pumpEventQueue();

      expect(transport.batchOrgs.toSet(), {'org-A', 'org-B'});
      expect(transport.batches, hasLength(2));
      // Both rows cleared, not just the first tenant's.
      expect(await db.select(db.syncQueue).get(), isEmpty);
    });

    test('one refused tenant does not stop the other tenant draining',
        () async {
      // The user has work queued in two schools and is removed from A.
      final storage = _FakeTokenStorage('org-A');
      final engine =
          SyncEngine(db: db, transport: transport, storage: storage);
      transport.failNetwork = true;

      await engine.enqueue(type: 'ATTEMPT', payload: {'x': 1});
      await pumpEventQueue();
      storage.org = 'org-B';
      await engine.enqueue(type: 'ATTEMPT', payload: {'x': 2});
      await pumpEventQueue();

      transport
        ..failNetwork = false
        ..forbiddenOrgs.add('org-A');

      await engine.drain(force: true);
      await pumpEventQueue();

      final left = await db.select(db.syncQueue).get();
      // B's event went through and is gone.
      expect(left.map((r) => r.organizationId), ['org-A']);
      // A's event is parked with its reason, NOT quarantined: a re-invite must
      // still be able to send it.
      expect(left.single.status, 'blocked');
      expect(left.single.lastError, contains('no longer a member'));
      expect(engine.blockedCount, 1);
      expect(engine.pendingCount, 0);

      // Both tenants were actually attempted — the point of the fix is that B
      // was not skipped, not merely that A errored.
      expect(transport.batchOrgs, containsAll(['org-A', 'org-B']));
    });

    test('a forced sync retries work a tenant refused', () async {
      final storage = _FakeTokenStorage('org-A');
      final engine =
          SyncEngine(db: db, transport: transport, storage: storage);
      transport.failNetwork = true;
      await engine.enqueue(type: 'ATTEMPT', payload: {'x': 1});
      await pumpEventQueue();

      transport.failNetwork = false;
      transport.forbiddenOrgs.add('org-A');
      await engine.drain(force: true);
      await pumpEventQueue();
      expect((await db.select(db.syncQueue).get()).single.status, 'blocked');

      // Re-invited: the user is a member again and presses "Sync now".
      transport.forbiddenOrgs.clear();
      await engine.drain(force: true);
      await pumpEventQueue();

      expect(await db.select(db.syncQueue).get(), isEmpty);
      expect(engine.blockedCount, 0);
    });

    test('a background drain does not spin on refused work', () async {
      final storage = _FakeTokenStorage('org-A');
      final engine =
          SyncEngine(db: db, transport: transport, storage: storage);
      transport.failNetwork = true;
      await engine.enqueue(type: 'ATTEMPT', payload: {'x': 1});
      await pumpEventQueue();

      transport
        ..failNetwork = false
        ..forbiddenOrgs.add('org-A');
      await engine.drain(force: true);
      await pumpEventQueue();
      final callsAfterRefusal = transport.postCalls;

      // An unforced drain must leave it alone. Re-posting a batch the server
      // keeps refusing would be a 403 on every app resume.
      await engine.drain();
      await pumpEventQueue();
      expect(transport.postCalls, callsAfterRefusal);
    });
  });
}
