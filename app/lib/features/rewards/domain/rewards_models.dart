/// Rewards/gamification payloads (GET /me/rewards, GET /leaderboard).
library;

import 'dart:convert';

/// One granted badge or achievement.
class RewardItem {
  const RewardItem({
    required this.key,
    required this.name,
    required this.description,
    required this.iconUrl,
    required this.tier,
    required this.awardedAt,
  });

  factory RewardItem.fromJson(Map<String, dynamic> json) {
    return RewardItem(
      key: json['key'] as String? ?? '',
      name: json['name'] as String? ?? '',
      description: json['description'] as String? ?? '',
      iconUrl: json['icon_url'] as String?,
      tier: (json['tier'] as num?)?.toInt() ?? 0,
      awardedAt: json['awarded_at'] as String? ?? '',
    );
  }

  final String key;
  final String name;
  final String description;
  final String? iconUrl;
  final int tier;
  final String awardedAt;
}

/// Streak counters from the server (server-date based, Phase 8).
class StreakInfo {
  const StreakInfo({
    required this.currentDaily,
    required this.longestDaily,
    required this.currentWeekly,
    required this.lastActivityDate,
  });

  factory StreakInfo.fromJson(Map<String, dynamic> json) {
    return StreakInfo(
      currentDaily: (json['current_daily'] as num?)?.toInt() ?? 0,
      longestDaily: (json['longest_daily'] as num?)?.toInt() ?? 0,
      currentWeekly: (json['current_weekly'] as num?)?.toInt() ?? 0,
      lastActivityDate: json['last_activity_date'] as String?,
    );
  }

  final int currentDaily;
  final int longestDaily;
  final int currentWeekly;
  final String? lastActivityDate;
}

/// Full GET /me/rewards response.
class RewardsSnapshot {
  const RewardsSnapshot({
    required this.xpBalance,
    required this.coinBalance,
    required this.streak,
    required this.badges,
    required this.achievements,
  });

  factory RewardsSnapshot.fromJson(Map<String, dynamic> json) {
    List<RewardItem> items(dynamic raw) {
      if (raw is! List) return const [];
      return [
        for (final entry in raw)
          if (entry is Map<String, dynamic>) RewardItem.fromJson(entry),
      ];
    }

    final streak = json['streak'];
    return RewardsSnapshot(
      xpBalance: (json['xp_balance'] as num?)?.toInt() ?? 0,
      coinBalance: (json['coin_balance'] as num?)?.toInt() ?? 0,
      streak: streak is Map<String, dynamic>
          ? StreakInfo.fromJson(streak)
          : const StreakInfo(
              currentDaily: 0,
              longestDaily: 0,
              currentWeekly: 0,
              lastActivityDate: null,
            ),
      badges: items(json['badges']),
      achievements: items(json['achievements']),
    );
  }

  final int xpBalance;
  final int coinBalance;
  final StreakInfo streak;
  final List<RewardItem> badges;
  final List<RewardItem> achievements;
}

/// One leaderboard row — display name only (D-050 privacy).
class LeaderboardEntry {
  const LeaderboardEntry({
    required this.rank,
    required this.name,
    required this.xp,
  });

  factory LeaderboardEntry.fromJson(Map<String, dynamic> json) {
    return LeaderboardEntry(
      rank: (json['rank'] as num?)?.toInt() ?? 0,
      name: json['name'] as String? ?? '',
      xp: (json['xp'] as num?)?.toInt() ?? 0,
    );
  }

  final int rank;
  final String name;
  final int xp;
}

/// Tolerant decoder helpers shared by repository/cubit tests.
RewardsSnapshot decodeRewardsSnapshot(String source) =>
    RewardsSnapshot.fromJson(jsonDecode(source) as Map<String, dynamic>);

List<LeaderboardEntry> decodeLeaderboardEntries(String source) {
  final raw = jsonDecode(source);
  if (raw is! Map<String, dynamic>) return const [];
  final entries = raw['entries'];
  if (entries is! List) return const [];
  return [
    for (final entry in entries)
      if (entry is Map<String, dynamic>) LeaderboardEntry.fromJson(entry),
  ];
}
