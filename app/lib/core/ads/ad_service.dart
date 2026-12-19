import 'dart:async';
import 'dart:io' show Platform;

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:google_mobile_ads/google_mobile_ads.dart';

/// AdMob facade (D-170).
///
/// Everything degrades to a no-op when the platform cannot serve ads:
/// web (the plugin has no web implementation), desktop, widget tests
/// (they run on the host VM), or if plugin init throws. Callers only
/// ever see `supported` and futures that complete — never an exception.
class AdService {
  AdService._();

  static final AdService instance = AdService._();

  /// Google's demo units — valid in every app, show test ads, and are the
  /// only ids safe to ship before the AdMob account exists. Override per
  /// build with --dart-define=AD_BANNER_ID=... / AD_REWARDED_ID=...
  static const String bannerAdUnitId = String.fromEnvironment(
    'AD_BANNER_ID',
    defaultValue: 'ca-app-pub-3940256099942544/9214589741',
  );
  static const String rewardedAdUnitId = String.fromEnvironment(
    'AD_REWARDED_ID',
    defaultValue: 'ca-app-pub-3940256099942544/5224354917',
  );

  bool _supported = !kIsWeb && (Platform.isAndroid || Platform.isIOS);
  bool _initialized = false;
  bool _rewardedLoading = false;
  BannerAd? _banner;
  RewardedAd? _rewarded;

  bool get supported => _supported;

  Future<void> init() async {
    if (!_supported || _initialized) return;
    try {
      await MobileAds.instance.initialize();
      _initialized = true;
    } catch (_) {
      // Plugin unavailable on this build — ads are simply off.
      _supported = false;
    }
  }

  /// The single home banner. Cached after the first successful load.
  Future<BannerAd?> loadBanner() async {
    if (!_supported) return null;
    await init();
    if (!_supported) return null;
    final existing = _banner;
    if (existing != null) return existing;
    final ad = BannerAd(
      adUnitId: bannerAdUnitId,
      size: AdSize.banner,
      request: const AdRequest(),
      listener: BannerAdListener(
        onAdLoaded: (loaded) => _banner = loaded as BannerAd,
        onAdFailedToLoad: (failed, _) {
          failed.dispose();
          _banner = null;
        },
      ),
    );
    await ad.load();
    return _banner;
  }

  /// Keep one rewarded ad ready for unlock flows (levels, content).
  Future<void> preloadRewarded() async {
    if (!_supported || _rewarded != null || _rewardedLoading) return;
    await init();
    if (!_supported || _rewardedLoading) return;
    _rewardedLoading = true;
    try {
      await RewardedAd.load(
        adUnitId: rewardedAdUnitId,
        request: const AdRequest(),
        rewardedAdLoadCallback: RewardedAdLoadCallback(
          onAdLoaded: (ad) {
            _rewarded = ad;
            _rewardedLoading = false;
          },
          onAdFailedToLoad: (_) => _rewardedLoading = false,
        ),
      );
    } catch (_) {
      _rewardedLoading = false;
    }
  }

  /// Show a rewarded ad; completes true only if the reward was earned.
  Future<bool> showRewarded() async {
    if (!_supported) return false;
    final ad = _rewarded;
    if (ad == null) {
      await preloadRewarded();
      return false;
    }
    final earned = Completer<bool>();
    ad.fullScreenContentCallback = FullScreenContentCallback(
      onAdDismissedFullScreenContent: (dismissed) {
        dismissed.dispose();
        _rewarded = null;
        unawaited(preloadRewarded());
        if (!earned.isCompleted) earned.complete(false);
      },
      onAdFailedToShowFullScreenContent: (failed, _) {
        failed.dispose();
        _rewarded = null;
        if (!earned.isCompleted) earned.complete(false);
      },
    );
    await ad.show(
      onUserEarnedReward: (_, __) {
        if (!earned.isCompleted) earned.complete(true);
      },
    );
    return earned.future;
  }
}
