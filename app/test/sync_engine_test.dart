import 'dart:async';

import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/core/database/app_database.dart';
import 'package:mathtricks_app/core/errors/app_exception.dart';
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

  @override
  Future<Map<String, dynamic>> postEvents(
    List<Map<String, dynamic>> events,
    String deviceId,
  ) async {
    postCalls += 1; // count ATTEMPTS, not successes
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
