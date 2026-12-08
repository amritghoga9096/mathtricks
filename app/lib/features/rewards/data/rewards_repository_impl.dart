import 'package:dio/dio.dart';

import 'package:mathtricks_app/core/constants/api_paths.dart';
import 'package:mathtricks_app/core/network/api_error.dart';
import 'package:mathtricks_app/core/network/api_client.dart';
import 'package:mathtricks_app/features/rewards/domain/rewards_models.dart';
import 'package:mathtricks_app/features/rewards/domain/rewards_repository.dart';

class RewardsRepositoryImpl implements RewardsRepository {
  RewardsRepositoryImpl({required this.api});

  final ApiClient api;

  @override
  Future<RewardsSnapshot> getRewards() async {
    try {
      final response = await api.dio.get(ApiPaths.base + ApiPaths.rewards);
      return RewardsSnapshot.fromJson(
        response.data as Map<String, dynamic>,
      );
    } on DioException catch (error) {
      throw mapApiError(error);
    }
  }

  @override
  Future<List<LeaderboardEntry>> getLeaderboard() async {
    try {
      final response = await api.dio.get(
        ApiPaths.base + ApiPaths.leaderboard,
        queryParameters: const {'days': 7},
      );
      return decodeLeaderboardEntries(
        response.data is Map<String, dynamic>
            ? '{"entries": ${(response.data as Map<String, dynamic>)['entries']}}'
            : response.data as String,
      );
    } on DioException catch (error) {
      throw mapApiError(error);
    }
  }
}
