/// Backend endpoint paths (single source of truth for the app).
abstract final class ApiPaths {
  // auth (Phase 4 contracts)
  static const login = '/api/v1/auth/login';
  static const logout = '/api/v1/auth/logout';
  static const refresh = '/api/v1/auth/refresh';
  static const register = '/api/v1/auth/register';
  static const me = '/api/v1/auth/me';
  // Phase 16 account flows (links land on the backend's HTML pages).
  static const forgotPassword = '/api/v1/auth/password/forgot';
  static const verifyEmail = '/api/v1/auth/verify-email';
  static const resendVerification = '/api/v1/auth/resend-verification';

  // Tenants (Phase 17, D-076).
  static const organizations = '/api/v1/orgs';

  // content (Phase 6 contracts)
  static const mathTree = '/api/v1/math/tree';
  static String mathNode(String nodeId) => '/api/v1/math/nodes/$nodeId';
  static String mathQuestions(String nodeId) =>
      '/api/v1/math/nodes/$nodeId/questions';

  // progress (Phase 7 contracts)
  static const levels = '/api/v1/progress/levels';
  static const sessions = '/api/v1/progress/sessions';
  static String session(String id) => '$sessions/$id';
  static String sessionAnswer(String id) => '$sessions/$id/answer';
  static String sessionComplete(String id) => '$sessions/$id/complete';
  static String sessionAbandon(String id) => '$sessions/$id/abandon';

  // gamification (Phase 8)
  static const rewards = '/api/v1/me/rewards';
  static const leaderboard = '/api/v1/leaderboard';

  // offline sync (Phase 9)
  static const syncEvents = '/api/v1/sync/events';
  static const syncStatus = '/api/v1/sync/status';
  static const syncChanges = '/api/v1/sync/changes';
}
