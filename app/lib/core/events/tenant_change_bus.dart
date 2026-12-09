import 'package:flutter/foundation.dart';

/// Broadcasts "the active tenant changed" (Phase 17, D-076).
///
/// Why a bus instead of each cubit listening to `AuthCubit`: the pages that
/// hold tenant-scoped data (content tree, rewards, leaderboard) live in three
/// different features and most of them are already on screen when a switch
/// happens. Making each one depend on the auth cubit would couple every
/// feature to auth for one rare event; a single notifier keeps the dependency
/// pointing the other way.
///
/// Deliberately not a ValueNotifier<bool>: the payload is irrelevant, only
/// "something changed, re-fetch" matters.
class TenantChangeBus extends ChangeNotifier {
  int _version = 0;

  /// Increments on every switch; pages may compare it if they need to.
  int get version => _version;

  void notifyChanged() {
    _version++;
    notifyListeners();
  }
}
