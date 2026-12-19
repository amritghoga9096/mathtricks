/// Global brand identity — admin-panel editable name + logo (D-173).
///
/// The backend serves the pair from `GET /api/v1/site/branding`
/// (Settings → Brand & logo in the admin panel writes it). `main()`
/// bootstraps [Brand.instance] cache-first, and [BrandScope] exposes it
/// as an [InheritedNotifier] so a rename lands live on every listening
/// surface — no restart needed for whichever screen is open.
library;

import 'package:flutter/widgets.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:mathtricks_app/core/network/api_client.dart';

/// Immutable snapshot of the current identity.
@immutable
class BrandData {
  const BrandData({required this.name, this.logoUrl});

  /// Display name shown on every surface.
  final String name;

  /// Absolute logo URL, or `null` when only the vector mark is used.
  final String? logoUrl;
}

const _kNameKey = 'brand_name';
const _kLogoKey = 'brand_logo_path';

/// App-wide brand notifier (singleton via [Brand.instance]).
class Brand extends ValueNotifier<BrandData> {
  Brand._() : super(const BrandData(name: 'RankAstra'));

  static final Brand instance = Brand._();

  /// Current display name — the shorthand every static call site uses.
  String get name => value.name;

  /// Load the shared_preferences cache, then refresh from the public
  /// endpoint. Any failure keeps whatever is already displayed — the
  /// default is a real brand name, never placeholder text.
  Future<void> bootstrap(ApiClient api) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final name = prefs.getString(_kNameKey);
      if (name != null && name.isNotEmpty) {
        value = BrandData(
          name: name,
          logoUrl: _absolute(api, prefs.getString(_kLogoKey)),
        );
      }
    } catch (_) {
      // First run or prefs unavailable — fall through to the network.
    }
    try {
      final res = await api.dio.get<Map<String, dynamic>>(
        '/api/v1/site/branding',
      );
      final data = res.data;
      if (data == null) return;
      final name = (data['name'] as String?)?.trim();
      final path = data['logo_url'] as String?;
      final next = BrandData(
        name: (name == null || name.isEmpty) ? value.name : name,
        logoUrl: _absolute(api, path),
      );
      value = next;
      try {
        final prefs = await SharedPreferences.getInstance();
        await prefs.setString(_kNameKey, next.name);
        await prefs.setString(_kLogoKey, path ?? '');
      } catch (_) {
        // Cache write is best-effort.
      }
    } catch (_) {
      // Offline or endpoint unreachable — keep the cached/default name.
    }
  }

  /// Server paths (`/static/...`) become absolute against the API origin;
  /// already-absolute URLs pass through untouched.
  static String? _absolute(ApiClient api, String? path) {
    if (path == null || path.isEmpty) return null;
    if (path.contains('://')) return path;
    final base = api.dio.options.baseUrl.replaceAll(RegExp(r'/+$'), '');
    return '$base$path';
  }
}

/// Sits above the router so every page — auth surfaces included — can
/// read the brand. Listening is opt-in through [BrandScope.of].
class BrandScope extends InheritedNotifier<Brand> {
  BrandScope({super.key, required super.child})
      : super(notifier: Brand.instance);

  /// Register a dependency when a scope is above (tests may omit it, in
  /// which case the singleton still answers with the default name).
  static Brand of(BuildContext context) {
    final scope = context.dependOnInheritedWidgetOfExactType<BrandScope>();
    return scope?.notifier ?? Brand.instance;
  }
}

/// Convenience for the common read: current display name.
String brandNameOf(BuildContext context) =>
    BrandScope.of(context).value.name;
