import 'package:dio/dio.dart';

import 'package:mathtricks_app/core/constants/api_paths.dart';
import 'package:mathtricks_app/core/network/api_client.dart';
import 'package:mathtricks_app/core/network/api_error.dart';
import 'package:mathtricks_app/features/rewards/domain/rewards_models.dart';
import 'package:mathtricks_app/features/rewards/domain/rewards_repository.dart';

class RewardsRepositoryImpl implements RewardsRepository {
  RewardsRepositoryImpl({required this.api});

  final ApiClient api;

  @override
  Future<RewardsSnapshot> getRewards() async {
    try {
      final response = await api.dio.get<dynamic>(ApiPaths.rewards);
      final data = response.data;
      if (data is! Map<String, dynamic>) {
        throw StateError('unexpected rewards payload');
      }
      return RewardsSnapshot.fromJson(data);
    } on DioException catch (error) {
      throw mapApiError(error);
    }
  }

  @override
  Future<List<LeaderboardEntry>> getLeaderboard() async {
    try {
      final response = await api.dio.get<dynamic>(
        ApiPaths.leaderboard,
        queryParameters: const {'days': 7},
      );
      final data = response.data;
      if (data is! Map<String, dynamic>) return const [];
      final entries = data['entries'];
      if (entries is! List) return const [];
      return [
        for (final entry in entries)
          if (entry is Map<String, dynamic>) LeaderboardEntry.fromJson(entry),
      ];
    } on DioException catch (error) {
      throw mapApiError(error);
    }
  }
}
