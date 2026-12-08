import 'package:drift/drift.dart';

/// Small key/value store for client-side runtime preferences
/// (device_id, sync watermark, last sync time — D-048).
class AppPrefs extends Table {
  TextColumn get key => text()();
  TextColumn get value => text()();

  @override
  Set<Column> get primaryKey => {key};
}
