import 'package:drift/drift.dart';

/// Content cache — server-owned rows replaced on refresh
/// (OFFLINE_SYNC_DESIGN §2: content store, never edited by the client).
class CachedNodes extends Table {
  TextColumn get id => text()();

  /// Full node payload JSON (as served by /math/nodes/{id}).
  TextColumn get payload => text()();

  DateTimeColumn get fetchedAt =>
      dateTime().withDefault(currentDateAndTime)();

  @override
  Set<Column> get primaryKey => {id};
}

class CachedQuestions extends Table {
  TextColumn get id => text()();

  TextColumn get nodeId => text()();

  /// Full question payload JSON (includes the answer schema — used
  /// for local verdicts while offline).
  TextColumn get payload => text()();

  /// Staleness detection without network (§2).
  IntColumn get contentVersion => integer().withDefault(const Constant(1))();

  DateTimeColumn get fetchedAt =>
      dateTime().withDefault(currentDateAndTime)();

  @override
  Set<Column> get primaryKey => {id};
}
