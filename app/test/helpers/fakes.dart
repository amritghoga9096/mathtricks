import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/features/auth/domain/auth_repository.dart';
import 'package:mathtricks_app/features/auth/domain/auth_user.dart';
import 'package:mathtricks_app/features/auth/domain/organization.dart';
import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/features/categories/domain/content_repository.dart';
import 'package:mathtricks_app/features/practice/domain/practice_models.dart';
import 'package:mathtricks_app/features/practice/domain/practice_repository.dart';
import 'package:mathtricks_app/features/rewards/domain/rewards_models.dart';
import 'package:mathtricks_app/features/rewards/domain/rewards_repository.dart';

/// In-memory auth repository for tests — no new packages required.
class FakeAuthRepository implements AuthRepository {
  /// Returned by [restoreSession] (null → stays signed out).
  AuthUser? session;

  /// Thrown once by the next login/register call, then cleared.
  Object? nextError;

  final List<String> calls = [];

  static const testUser = AuthUser(
    id: 'user-1',
    email: 'student@example.com',
    displayName: 'Test Student',
    emailVerified: true,
    mfaEnabled: false,
  );

  @override
  Future<AuthSession> login({
    required String email,
    required String password,
  }) async {
    calls.add('login:$email');
    final error = nextError;
    if (error != null) {
      nextError = null;
      throw error;
    }
    return const AuthSession(
      accessToken: 'access',
      refreshToken: 'refresh',
      user: testUser,
    );
  }

  @override
  Future<String> register({
    required String email,
    required String password,
    required String displayName,
  }) async {
    calls.add('register:$displayName');
    final error = nextError;
    if (error != null) {
      nextError = null;
      throw error;
    }
    return 'Registration successful. Please verify your email.';
  }

  @override
  Future<AuthUser?> restoreSession() async {
    calls.add('restore');
    return session;
  }

  @override
  Future<void> logout() async {
    calls.add('logout');
    session = null;
  }

  // --- Phase 16 account flows ---

  @override
  Future<String> requestPasswordReset({required String email}) async {
    calls.add('forgot:$email');
    final error = nextError;
    if (error != null) {
      nextError = null;
      throw error;
    }
    return 'If the account exists, a reset email was sent';
  }

  @override
  Future<String> verifyEmail({required String token}) async {
    calls.add('verify:$token');
    final error = nextError;
    if (error != null) {
      nextError = null;
      throw error;
    }
    return 'Email verified successfully';
  }

  // --- Phase 17 tenants ---

  List<OrganizationMembership> organizations = const [];
  String? activeOrg;
  Object? orgError;

  @override
  Future<List<OrganizationMembership>> myOrganizations() async {
    calls.add('orgs');
    final error = orgError;
    if (error != null) {
      orgError = null;
      throw error;
    }
    return organizations;
  }

  @override
  Future<String?> readActiveOrganization() async => activeOrg;

  @override
  Future<void> selectOrganization(String? organizationId) async {
    calls.add('selectOrg:${organizationId ?? 'platform'}');
    activeOrg = organizationId;
  }

  @override
  Future<String> resendVerification({required String email}) async {
    calls.add('resend:$email');
    final error = nextError;
    if (error != null) {
      nextError = null;
      throw error;
    }
    return 'If the account exists, a verification email was sent';
  }
}

// ---------------------------------------------------------------------------
// Phase 12 — content + practice fakes
// ---------------------------------------------------------------------------

class FakeContentRepository implements ContentRepository {
  Object? nextError;
  List<ContentNodeModel> tree = const [];
  ContentNodeModel? node;
  List<QuestionModel> questions = const [];

  @override
  Future<List<ContentNodeModel>> fetchTree() async {
    final error = nextError;
    if (error != null) {
      nextError = null;
      throw error;
    }
    return tree;
  }

  @override
  Future<ContentNodeModel> fetchNode(String nodeId) async {
    final error = nextError;
    if (error != null) {
      nextError = null;
      throw error;
    }
    return node ??
        ContentNodeModel(
          id: nodeId,
          type: 'topic',
          slug: 'topic',
          title: 'Topic $nodeId',
        );
  }

  @override
  Future<List<QuestionModel>> fetchQuestions(String nodeId) async {
    final error = nextError;
    if (error != null) {
      nextError = null;
      throw error;
    }
    return questions;
  }
}

class FakePracticeRepository implements PracticeRepository {
  /// Session as returned by startFree.
  PracticeSessionModel session = const PracticeSessionModel(
    id: 'session-1',
    mode: 'free',
    status: 'in_progress',
    totalQuestions: 2,
    answered: 0,
    correctCount: 0,
    score: 0,
  );

  List<QuestionModel> questions = const [];

  /// When true, the first startFree throws session_in_progress once.
  bool failWithActiveSession = false;

  /// When true, startFree throws a network AppException (offline path).
  bool failNetwork = false;

  /// When true, startFree succeeds but questions come back empty.
  bool emptyQuestions = false;

  /// When set, startFree succeeds with a session whose total differs
  /// from the question list length (nested-content guard).
  int? forcedTotalQuestions;

  /// Verdicts returned by successive submitAnswer calls.
  List<bool> verdicts = const [true, false];

  /// Thrown once by the next submitAnswer call, then cleared.
  Object? answerError;

  final List<String> calls = [];
  int _submitCount = 0;

  @override
  Future<PracticeSessionModel> startFree(String nodeId) async {
    calls.add('start:$nodeId');
    if (failNetwork) {
      throw const AppException(
        'network',
        'Cannot reach the server. Check your connection.',
      );
    }
    if (failWithActiveSession) {
      failWithActiveSession = false;
      throw const AppException(
        'session_in_progress',
        'Finish your current session first',
        statusCode: 409,
        details: {'session_id': 'stale-session'},
      );
    }
    final forced = forcedTotalQuestions;
    if (forced != null && forced != session.totalQuestions) {
      return PracticeSessionModel(
        id: session.id,
        mode: session.mode,
        status: session.status,
        totalQuestions: forced,
        answered: session.answered,
        correctCount: session.correctCount,
        score: session.score,
      );
    }
    return session;
  }

  @override
  Future<List<QuestionModel>> loadQuestions(String nodeId) async {
    calls.add('questions:$nodeId');
    if (emptyQuestions) return const [];
    return questions;
  }

  @override
  Future<AnswerVerdict> submitAnswer({
    required String sessionId,
    required String questionId,
    required dynamic answer,
    required int timeSpentMs,
  }) async {
    calls.add('answer:$questionId:$answer');
    final error = answerError;
    if (error != null) {
      answerError = null;
      throw error;
    }
    final index = _submitCount < verdicts.length ? _submitCount : 0;
    _submitCount++;
    return AnswerVerdict(isCorrect: verdicts[index], duplicate: false);
  }

  @override
  Future<SessionOutcome> complete(String sessionId) async {
    calls.add('complete:$sessionId');
    final total = forcedTotalQuestions ?? session.totalQuestions;
    final correct = verdicts.where((v) => v).length;
    final bounded = correct > total ? total : correct;
    return SessionOutcome(
      session: PracticeSessionModel(
        id: session.id,
        mode: session.mode,
        status: 'completed',
        totalQuestions: total,
        answered: total,
        correctCount: bounded,
        score: bounded,
        startedAt: session.startedAt,
        endedAt: '2026-12-08T00:00:00Z',
        durationMs: 60000,
      ),
      xpAwarded: 20,
      coinAwarded: 5,
      newBadges: const ['badge:newbie'],
      xpBalance: 20,
      coinBalance: 5,
    );
  }

  @override
  Future<void> abandon(String sessionId) async {
    calls.add('abandon:$sessionId');
  }

  // --- offline (D-047) ----------------------------------------------------

  @override
  Future<(PracticeSessionModel, List<QuestionModel>)> startOffline(
    String nodeId,
  ) async {
    calls.add('startOffline:$nodeId');
    if (emptyQuestions) {
      throw const AppException(
        'offline',
        'You are offline and these questions are not downloaded yet.',
      );
    }
    return (session, questions);
  }

  @override
  Future<void> queueAttempt({
    required String sessionId,
    required String nodeId,
    required String questionId,
    required dynamic answer,
    required bool isLast,
    required int answered,
    required int correct,
  }) async {
    calls.add('queue:$questionId:$answer:last=$isLast'
        ':answered=$answered:correct=$correct');
  }

  @override
  Future<PracticeSessionModel> finishOffline(
    String sessionId, {
    required int answered,
    required int correct,
  }) async {
    calls.add('finish:$sessionId:answered=$answered:correct=$correct');
    return PracticeSessionModel(
      id: sessionId,
      mode: 'free',
      nodeId: session.nodeId,
      status: 'completed',
      totalQuestions: session.totalQuestions,
      answered: answered,
      correctCount: correct,
      score: correct,
      endedAt: '2026-12-08T00:00:00Z',
    );
  }

  @override
  Future<void> abandonOffline(String sessionId) async {
    calls.add('abandonOffline:$sessionId');
  }
}


/// In-memory rewards/leaderboard (D-049 tests).
class FakeRewardsRepository implements RewardsRepository {
  int xp = 250;
  int coins = 40;
  bool failRewards = false;
  bool failLeaderboard = false;

  @override
  Future<RewardsSnapshot> getRewards() async {
    if (failRewards) {
      throw const AppException('network', 'Cannot reach the server.');
    }
    return RewardsSnapshot(
      xpBalance: xp,
      coinBalance: coins,
      streak: const StreakInfo(
        currentDaily: 3,
        longestDaily: 9,
        currentWeekly: 4,
        lastActivityDate: '2026-12-08',
      ),
      badges: const [
        RewardItem(
          key: 'first_run',
          name: 'First Steps',
          description: 'Finished one run',
          iconUrl: null,
          tier: 1,
          awardedAt: '2026-12-01T00:00:00Z',
        ),
      ],
      achievements: const [
        RewardItem(
          key: 'streak_3',
          name: 'On Fire',
          description: 'Practised three days running',
          iconUrl: null,
          tier: 2,
          awardedAt: '2026-12-05T00:00:00Z',
        ),
      ],
    );
  }

  @override
  Future<List<LeaderboardEntry>> getLeaderboard() async {
    if (failLeaderboard) return const [];
    return const [
      LeaderboardEntry(rank: 1, name: 'Asha', xp: 300),
      LeaderboardEntry(rank: 2, name: 'Ben', xp: 120),
    ];
  }
}
