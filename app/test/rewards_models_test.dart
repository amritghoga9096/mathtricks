import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/features/rewards/domain/rewards_models.dart';

void main() {
  test('RewardsSnapshot.fromJson tolerates missing pieces', () {
    final snapshot = decodeRewardsSnapshot('''
      {"xp_balance": 120, "coin_balance": 9}
    ''');
    expect(snapshot.xpBalance, 120);
    expect(snapshot.coinBalance, 9);
    expect(snapshot.streak.currentDaily, 0);
    expect(snapshot.badges, isEmpty);
    expect(snapshot.achievements, isEmpty);
  });

  test('RewardsSnapshot.fromJson reads streak/badges/achievements', () {
    final snapshot = decodeRewardsSnapshot('''
      {
        "xp_balance": 500,
        "coin_balance": 30,
        "streak": {
          "current_daily": 5,
          "longest_daily": 12,
          "current_weekly": 4,
          "last_activity_date": "2026-12-08"
        },
        "badges": [
          {"key": "b1", "name": "Starter", "tier": 1,
           "awarded_at": "2026-12-01T00:00:00+00:00"}
        ],
        "achievements": [
          {"key": "a1", "name": "On Fire", "description": "3-day streak",
           "tier": 2, "awarded_at": "2026-12-05T00:00:00+00:00"}
        ]
      }
    ''');
    expect(snapshot.streak.currentDaily, 5);
    expect(snapshot.streak.longestDaily, 12);
    expect(snapshot.badges.single.name, 'Starter');
    expect(snapshot.achievements.single.description, '3-day streak');
  });

  test('decodeLeaderboardEntries handles empty/garbage', () {
    expect(decodeLeaderboardEntries('{"entries": []}'), isEmpty);
    expect(decodeLeaderboardEntries('[]'), isEmpty);
    expect(decodeLeaderboardEntries('{"entries": "oops"}'), isEmpty);

    final entries = decodeLeaderboardEntries(
      '{"entries": [{"rank": 1, "name": "Asha", "xp": 100}]}',
    );
    expect(entries.single.rank, 1);
    expect(entries.single.name, 'Asha');
    expect(entries.single.xp, 100);
  });
}
