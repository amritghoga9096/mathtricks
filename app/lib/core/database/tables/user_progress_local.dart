import 'package:drift/drift.dart';

/// Local (provisional) practice sessions started offline — the server
/// confirms them when ATTEMPT events drain (OFFLINE_SYNC_DESIGN §7).
class LocalSessions extends Table {
  /// Client-generated UUID — becomes the server session id at sync.
  TextColumn get id => text()();

  TextColumn get nodeId => text()();

  TextColumn get status =>
      text().withDefault(const Constant('open'))(); // open|completed|synced

  IntColumn get totalQuestions =>
      integer().withDefault(const Constant(0))();
  IntColumn get answered => integer().withDefault(const Constant(0))();
  IntColumn get correctCount =>
      integer().withDefault(const Constant(0))();

  DateTimeColumn get createdAt =>
      dateTime().withDefault(currentDateAndTime)();

  @override
  Set<Column> get primaryKey => {id};
}
