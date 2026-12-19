import 'dart:async';
import 'dart:io' show Platform;

import 'package:flutter/foundation.dart' show debugPrint, kIsWeb;
import 'package:razorpay_flutter/razorpay_flutter.dart';

import 'package:mathtricks_app/core/network/api_client.dart';
import 'package:mathtricks_app/core/branding/brand.dart';

/// Plus checkout + entitlement cache (D-171b).
///
/// The server order/verify endpoints carry the key material — the app
/// only ever sees `key_id` and amounts from `/payments/order`. On web
/// and in widget tests the service is a no-op that reports a friendly
/// message; nothing here can throw at a caller.
class CheckoutService {
  CheckoutService._();

  static final CheckoutService instance = CheckoutService._();

  /// null = unknown (fetch not done or failed), true/false = known.
  static bool? premium;
  static DateTime? premiumUntil;

  static bool get supported =>
      !kIsWeb && (Platform.isAndroid || Platform.isIOS);

  static Razorpay? _razorpay;

  /// Reads `GET /payments/entitlement`. Failures (offline, signed out)
  /// leave the cache untouched so the next visit can retry.
  static Future<bool> fetchPremium(ApiClient api) async {
    if (premium != null) return premium!;
    try {
      final resp = await api.dio.get<dynamic>('/api/v1/payments/entitlement');
      final data = resp.data;
      if (data is Map<String, dynamic>) {
        premium = data['premium'] == true;
        final exp = data['expires_at'];
        if (exp is String) premiumUntil = DateTime.tryParse(exp);
        return premium!;
      }
    } catch (err) {
      debugPrint('entitlement fetch skipped: $err');
    }
    return false;
  }

  /// Runs the full upgrade flow: create order → Razorpay sheet →
  /// signature verify. Returns null on success, otherwise a
  /// user-facing message (never throws).
  static Future<String?> upgrade({
    required ApiClient api,
    String? email,
    String? phone,
  }) async {
    if (!supported) {
      return 'Open the ${Brand.instance.name} app on your phone to upgrade.';
    }
    final Map<String, dynamic> order;
    try {
      final resp = await api.dio.post<dynamic>(
        '/api/v1/payments/order',
        data: {'plan_key': 'plus_monthly'},
      );
      final data = resp.data;
      if (data is! Map<String, dynamic>) {
        return 'Could not start checkout — try again.';
      }
      order = data;
    } catch (err) {
      debugPrint('order failed: $err');
      return 'Could not start checkout — check your connection.';
    }

    final done = Completer<String?>();
    final razorpay = Razorpay();
    _razorpay = razorpay;

    razorpay.on(Razorpay.EVENT_PAYMENT_SUCCESS, (PaymentSuccessResponse res) {
      _verify(api, res).then(done.complete).whenComplete(_teardown);
    });
    razorpay.on(Razorpay.EVENT_PAYMENT_ERROR, (PaymentFailureResponse res) {
      done.complete(
        res.message ?? 'Payment failed or was cancelled.',
      );
      _teardown();
    });
    razorpay.on(Razorpay.EVENT_EXTERNAL_WALLET, (ExternalWalletResponse res) {
      done.complete(
        'Payment continued in ${res.walletName ?? 'an external wallet'} — '
        'complete it there, then reopen this screen.',
      );
      _teardown();
    });

    razorpay.open(<String, dynamic>{
      'key': order['key_id'],
      'order_id': order['order_id'],
      'amount': order['amount'],
      'currency': order['currency'] ?? 'INR',
      'name': Brand.instance.name,
      'description': order['plan_name'] ?? 'Plus — 30 days',
      'prefill': <String, dynamic>{
        if (email != null && email.isNotEmpty) 'email': email,
        if (phone != null && phone.isNotEmpty) 'contact': phone,
      },
      'theme': <String, dynamic>{'color': '#4F46E5'},
    });
    return done.future;
  }

  static Future<String?> _verify(
    ApiClient api,
    PaymentSuccessResponse res,
  ) async {
    try {
      await api.dio.post<dynamic>(
        '/api/v1/payments/verify',
        data: {
          'order_id': res.orderId ?? '',
          'payment_id': res.paymentId ?? '',
          'signature': res.signature ?? '',
        },
      );
      premium = true;
      return null; // success
    } catch (err) {
      debugPrint('verify failed: $err');
      return 'Payment received but verification failed — '
          'it will be confirmed automatically, check back in a minute.';
    }
  }

  static void _teardown() {
    _razorpay?.clear();
    _razorpay = null;
  }
}
