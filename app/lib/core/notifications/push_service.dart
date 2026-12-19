import 'dart:io' show Platform;

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart' show kIsWeb, debugPrint;
import 'package:flutter_local_notifications/flutter_local_notifications.dart';

import 'package:mathtricks_app/core/branding/brand.dart';
import 'package:mathtricks_app/core/network/api_client.dart';

/// FCM plumbing (D-172).
///
/// Android-only in practice (iOS would need the APNs key in Firebase —
/// out of scope until there is an Apple developer account). Everything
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
  final FlutterLocalNotificationsPlugin _local =
      FlutterLocalNotificationsPlugin();

  bool get supported => _supported;

  /// Last known FCM token (null until Firebase is up).
  String? get token => _token;

  /// Called once from main(): permissions, channel, listeners, and the
  /// first registration. Never throws.
  Future<void> init() async {
    if (!_supported || _initialized) return;
    try {
      await Firebase.initializeApp();
      final messaging = FirebaseMessaging.instance;
      await messaging.requestPermission(alert: true, badge: true, sound: true);
      await _ensureChannel();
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
      FirebaseMessaging.onMessageOpenedApp.listen((_) => _onOpened());
      final initial = await messaging.getInitialMessage();
      if (initial != null) _onOpened();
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
    );
  }

  void _onOpened() {
    // v1: the tap brings the app forward; deep-route polish lands with
    // the levels/notifications UI pass (PP decision log).
  }

  Future<void> _showLocal(String title, String body) async {
    try {
      await _local.show(
        id: DateTime.now().millisecondsSinceEpoch ~/ 1000,
        title: title,
        body: body,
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
