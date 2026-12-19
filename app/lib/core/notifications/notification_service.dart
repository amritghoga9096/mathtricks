import 'package:flutter/foundation.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';

/// Local notifications (D-166): OS permission flow + one daily practice
/// reminder.
///
/// Everything no-ops on web (the plugin has no web implementation) and
/// every plugin call is wrapped so a device without notifications can
/// never take the app down. Real push — FCM — is a separate integration
/// that needs a Firebase project; this service is the seam it will plug
/// into.
class NotificationService {
  NotificationService._();

  static final NotificationService instance = NotificationService._();

  static const _dailyReminderId = 0;

  final FlutterLocalNotificationsPlugin _plugin =
      FlutterLocalNotificationsPlugin();

  bool _initialized = false;

  /// Boot the plugin once; false on web or when the platform refuses.
  Future<bool> init() async {
    if (kIsWeb) return false;
    if (_initialized) return true;
    try {
      const settings = InitializationSettings(
        android: AndroidInitializationSettings('@mipmap/ic_launcher'),
        // Permission is asked explicitly in [requestPermission], not as a
        // side effect of init, so the flow stays controllable.
        iOS: DarwinInitializationSettings(
          requestAlertPermission: false,
          requestBadgePermission: false,
          requestSoundPermission: false,
        ),
        macOS: DarwinInitializationSettings(
          requestAlertPermission: false,
          requestBadgePermission: false,
          requestSoundPermission: false,
        ),
      );
      _initialized = (await _plugin.initialize(settings: settings)) ?? false;
    } catch (_) {
      _initialized = false;
    }
    return _initialized;
  }

  /// Asks the OS for notification permission (Android 13+ / iOS).
  /// Returns false only when the platform itself could not be reached —
  /// a user declining is still a completed flow the OS will remember.
  Future<bool> requestPermission() async {
    if (kIsWeb) return false;
    if (!await init()) return false;
    try {
      final android = _plugin.resolvePlatformSpecificImplementation<
          AndroidFlutterLocalNotificationsPlugin>();
      await android?.requestNotificationsPermission();

      final ios = _plugin.resolvePlatformSpecificImplementation<
          IOSFlutterLocalNotificationsPlugin>();
      await ios?.requestPermissions(alert: true, badge: true, sound: true);
      return true;
    } catch (_) {
      return false;
    }
  }

  /// Schedules the daily "keep your streak" nudge (id [_dailyReminderId]).
  Future<void> enableDailyReminder() async {
    if (kIsWeb) return;
    if (!await requestPermission()) return;
    try {
      await _plugin.periodicallyShow(
        id: _dailyReminderId,
        title: 'Keep your streak alive',
        body: 'One quick practice run keeps your streak burning.',
        repeatInterval: RepeatInterval.daily,
        // Inexact: no exact-alarm permission needed on Android 12+, and
        // a reminder minutes off schedule is still a good reminder.
        androidScheduleMode: AndroidScheduleMode.inexactAllowWhileIdle,
        notificationDetails: const NotificationDetails(
          android: AndroidNotificationDetails(
            'daily_practice',
            'Daily practice',
            channelDescription:
                'A daily nudge to keep the practice streak alive.',
            importance: Importance.defaultImportance,
            priority: Priority.defaultPriority,
          ),
          iOS: DarwinNotificationDetails(),
          macOS: DarwinNotificationDetails(),
        ),
      );
    } catch (_) {
      // Scheduling is best-effort; the app must not fail over a reminder.
    }
  }

  Future<void> disableDailyReminder() async {
    if (kIsWeb) return;
    try {
      await _plugin.cancel(id: _dailyReminderId);
    } catch (_) {
      // Same best-effort rule as enable.
    }
  }
}
