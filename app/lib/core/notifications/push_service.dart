import 'dart:io' show Platform;

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart' show kIsWeb, debugPrint;
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:go_router/go_router.dart';

import 'package:mathtricks_app/core/branding/brand.dart';
import 'package:mathtricks_app/core/network/api_client.dart';

/// Internal route from a notification `data.route` payload (D-175).
///
/// Only a whitelisted in-app path comes back — external URLs,
/// protocol-relative `//host` tricks and unknown screens are dropped so
/// a stale or hostile payload can never steer the router elsewhere.
String? safePushRoute(Object? raw) {
  if (raw is! String || !raw.startsWith('/')) return null;
  const exact = <String>{
    '/',
    '/categories',
    '/rewards',
    '/levels',
    '/activity',
    '/profile',
  };
  if (exact.contains(raw)) return raw;
  const prefixes = ['/node/', '/levels/', '/practice/'];
  for (final p in prefixes) {
    if (raw.startsWith(p)) return raw;
  }
  return null;
}

/// FCM plumbing (D-172).
///
/// Remote delivery is Android-only in practice (iOS needs the APNs key
/// in Firebase — an Apple developer account). Tap routing (D-175) works
/// for any delivered notification, including iOS local ones. Everything
/// degrades to a no-op when Firebase cannot start: web, desktop, widget
/// tests, or a missing/invalid google-services.json. Callers only see
/// futures that complete.
class PushService {
  PushService._();

  static final PushService instance = PushService._();

  static const String _channelId = 'mathtricks_push';
  static const String _channelName = 'Updates';

  bool _supported = !kIsWeb && (Platform.isAndroid || Platform.isIOS);
  bool _initialized = false;
  String? _token;
  String? _registeredToken;
  GoRouter? _router; // set from main() so taps can navigate (D-175)
  final FlutterLocalNotificationsPlugin _local =
      FlutterLocalNotificationsPlugin();

  bool get supported => _supported;

  /// Last known FCM token (null until Firebase is up).
  String? get token => _token;

  /// Called once from main(): permissions, channel, listeners, and the
  /// first registration. Never throws.
  Future<void> init({GoRouter? router}) async {
    if (router != null) _router = router;
    if (!_supported || _initialized) return;
    try {
      await Firebase.initializeApp();
      final messaging = FirebaseMessaging.instance;
      await messaging.requestPermission(alert: true, badge: true, sound: true);
      await _ensureChannel();
      await _local.initialize(
        settings: const InitializationSettings(
          android: AndroidInitializationSettings('@mipmap/ic_launcher'),
          iOS: DarwinInitializationSettings(),
        ),
        onDidReceiveNotificationResponse: (resp) =>
            _goRoute(safePushRoute(resp.payload)),
      );
      // firebase_messaging 17 deprecates the token API in favour of
      // register()/onRegistered, but those yield a Firebase Installation
      // ID (FID), not an FCM registration token — the backend sender is
      // built for FCM tokens, so we keep the working token API (still
      // functional in v17) until the coordinated FID migration (PP).
      // ignore: deprecated_member_use
      _token = await messaging.getToken();
      // ignore: deprecated_member_use
      messaging.onTokenRefresh.listen((t) {
        _token = t;
        _registeredToken = null; // force re-register
      });
      FirebaseMessaging.onMessage.listen(_onForeground);
      FirebaseMessaging.onMessageOpenedApp.listen(_onOpened);
      final initial = await messaging.getInitialMessage();
      if (initial != null) _onOpened(initial);
      _initialized = true;
    } catch (err) {
      // No google-services.json / plugin issue — push is simply off.
      debugPrint('PushService disabled: $err');
      _supported = false;
    }
  }

  /// POST the current token to the backend. Skipped when the same token
  /// is already registered (home rebuilds happen often; the endpoint is
  /// rate-limited).
  Future<void> register(ApiClient api) async {
    if (!_supported || _token == null) return;
    if (_registeredToken == _token) return;
    try {
      await api.dio.post<dynamic>(
        '/api/v1/push/register',
        data: {'token': _token, 'platform': Platform.isIOS ? 'ios' : 'android'},
      );
      _registeredToken = _token;
    } catch (err) {
      // Offline /401 — retried on the next home load.
      debugPrint('push register skipped: $err');
    }
  }

  Future<void> _ensureChannel() async {
    final android = _local.resolvePlatformSpecificImplementation<
        AndroidFlutterLocalNotificationsPlugin>();
    if (android == null) return;
    await android.createNotificationChannel(
      const AndroidNotificationChannel(
        _channelId,
        _channelName,
        description: 'Practice reminders and product updates',
        importance: Importance.high,
      ),
    );
  }

  void _onForeground(RemoteMessage message) {
    final notification = message.notification;
    if (notification == null) return; // data-only: handled by backend
    _showLocal(
      notification.title ?? Brand.instance.name,
      notification.body ?? '',
      payload: safePushRoute(message.data['route']),
    );
  }

  void _onOpened(RemoteMessage message) {
    _goRoute(safePushRoute(message.data['route']));
  }

  /// Navigate to an internal route; no route, no router, or a bad
  /// target degrades to "the tap brings the app forward" (D-175 v1
  /// behaviour), so nothing can throw from a notification callback.
  void _goRoute(String? route) {
    final router = _router;
    if (route == null || router == null) return;
    try {
      router.go(route);
    } catch (err) {
      debugPrint('push route skipped: $err');
    }
  }

  Future<void> _showLocal(String title, String body, {String? payload}) async {
    try {
      await _local.show(
        id: DateTime.now().millisecondsSinceEpoch ~/ 1000,
        title: title,
        body: body,
        payload: payload,
        notificationDetails: const NotificationDetails(
          android: AndroidNotificationDetails(
            _channelId,
            _channelName,
            channelDescription: 'Practice reminders and product updates',
            importance: Importance.high,
            priority: Priority.high,
          ),
        ),
      );
    } catch (err) {
      debugPrint('local notification failed: $err');
    }
  }
}

/// Background isolate entry — must be a top-level function. FCM already
/// shows the system notification for notification payloads while the
/// app is backgrounded; this handler exists so data-only messages do
/// not crash the isolate.
@pragma('vm:entry-point')
Future<void> firebaseMessagingBackgroundHandler(RemoteMessage message) async {
  // Intentionally minimal — see PP (D-172).
}
