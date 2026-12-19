import 'package:dio/dio.dart' show DioException;
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/core/network/api_client.dart';
import 'package:mathtricks_app/core/utils/answer_check.dart';
import 'package:mathtricks_app/core/utils/uuid.dart';
import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/shared/widgets/confirm_dialog.dart';
import 'package:mathtricks_app/shared/widgets/countdown_timer.dart';

enum _Phase { loading, locked, error, playing, feedback, leaving, done }

/// Server-scored level run (D-169): start/resume a `level` session,
/// answer each question (local verdict for instant feedback, server as
/// the authority), then collect XP/coins/badges on completion.
class LevelSessionPage extends StatefulWidget {
  const LevelSessionPage({super.key, required this.levelId});

  final String levelId;

  @override
  State<LevelSessionPage> createState() => _LevelSessionPageState();
}

class _LevelSessionPageState extends State<LevelSessionPage> {
  _Phase _phase = _Phase.loading;
  String _message = '';
  String? _sessionId;
  List<QuestionModel> _questions = [];
  final Set<String> _answered = {};
  int _index = 0;
  int _startedAtMs = 0;
  bool _correctLast = false;
  dynamic _givenLast;
  Map<String, dynamic>? _result;
  bool _busy = false;

  // current answer draft
  String? _selectedKey;
  final _textController = TextEditingController();

  QuestionModel get _question => _questions[_index];

  bool _started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    // AppScope lookup must not run inside initState (dependOn assert).
    if (_started) return;
    _started = true;
    // Deferred past the build phase — _start's first act is setState.
    Future.microtask(_start);
  }

  @override
  void dispose() {
    _textController.dispose();
    super.dispose();
  }

  Future<void> _start() async {
    final scope = AppScope.maybeOf(context);
    if (scope == null) {
      setState(() {
        _phase = _Phase.error;
        _message = 'Not signed in.';
      });
      return;
    }
    final api = scope.api;
    setState(() {
      _phase = _Phase.loading;
      _message = '';
    });
    try {
      final resp = await api.dio.post<dynamic>(
        '/api/v1/progress/sessions',
        data: {'mode': 'level', 'level_id': widget.levelId},
      );
      final data = resp.data;
      _sessionId = data is Map<String, dynamic> ? data['id'] as String? : null;
      await _loadQuestions(api);
      if (mounted) setState(() => _phase = _Phase.playing);
    } on DioException catch (err) {
      final status = err.response?.statusCode;
      final body = err.response?.data;
      final code = body is Map<String, dynamic>
          ? ((body['error'] as Map<String, dynamic>?)?['code'] as String?)
          : null;
      if (status == 403 && code == 'level_locked') {
        if (!mounted) return;
        setState(() {
          _phase = _Phase.locked;
          _message = 'Complete the previous level (or watch the ad on the '
              'Levels screen) to unlock this one.';
        });
        return;
      }
      if (status == 409 && code == 'session_in_progress') {
        final details =
            (body['error'] as Map<String, dynamic>?)?['details'];
        final active = details is Map<String, dynamic>
            ? details['session_id'] as String?
            : null;
        if (active != null) {
          await _resume(api, active);
          return;
        }
      }
      debugPrint('level start failed: $err');
      if (!mounted) return;
      setState(() {
        _phase = _Phase.error;
        _message = status == 409
            ? 'Another practice session is still open — finish it first.'
            : 'Could not start this level. Check your connection.';
      });
    } catch (err) {
      debugPrint('level start failed: $err');
      if (!mounted) return;
      setState(() {
        _phase = _Phase.error;
        _message = 'Could not start this level. Check your connection.';
      });
    }
  }

  Future<void> _resume(ApiClient api, String sessionId) async {
    _sessionId = sessionId;
    try {
      final detail = await api.dio.get<dynamic>(
        '/api/v1/progress/sessions/$sessionId',
      );
      final data = detail.data;
      if (data is Map<String, dynamic>) {
        final attempts = data['attempts'];
        if (attempts is List) {
          for (final a in attempts) {
            if (a is Map<String, dynamic> && a['question_id'] is String) {
              _answered.add(a['question_id'] as String);
            }
          }
        }
      }
      await _loadQuestions(api);
      // land on the first unanswered question (stable server order)
      _index = _questions.indexWhere((q) => !_answered.contains(q.id));
      if (_index < 0) _index = _questions.length - 1;
      if (_questions.isEmpty) {
        if (!mounted) return;
        setState(() {
          _phase = _Phase.error;
          _message = 'This session has no questions left to answer.';
        });
        return;
      }
      if (!mounted) return;
      setState(() => _phase = _Phase.playing);
    } catch (err) {
      debugPrint('resume failed: $err');
      if (!mounted) return;
      setState(() {
        _phase = _Phase.error;
        _message = 'Could not resume your session.';
      });
    }
  }

  Future<void> _loadQuestions(ApiClient api) async {
    final resp = await api.dio.get<dynamic>(
      '/api/v1/progress/sessions/$_sessionId/questions',
    );
    final data = resp.data;
    _questions = [
      if (data is List)
        for (final row in data)
          if (row is Map<String, dynamic>) QuestionModel.fromJson(row),
    ];
    _restartQuestionClock();
  }

  void _restartQuestionClock() {
    _startedAtMs = DateTime.now().millisecondsSinceEpoch;
    _selectedKey = null;
    _textController.clear();
  }

  bool get _canSubmit => switch (_question.type) {
        'mcq' || 'missing_number' => _selectedKey != null,
        'true_false' => true,
        _ => _textController.text.trim().isNotEmpty,
      };

  dynamic _collectAnswer() {
    switch (_question.type) {
      case 'mcq':
      case 'missing_number':
        return _selectedKey;
      case 'true_false':
        return null; // set by the True/False buttons directly
      default:
        final raw = _textController.text.trim();
        return double.tryParse(raw) ?? raw;
    }
  }

  Future<void> _submit(dynamic given) async {
    if (_busy || _phase != _Phase.playing) return;
    final scope = AppScope.maybeOf(context);
    if (scope == null || _sessionId == null) return;
    setState(() => _busy = true);
    final verdict = checkAnswer(
      qtype: _question.type,
      schema: _question.answer,
      options: _question.options,
      given: given,
    );
    final spent = DateTime.now().millisecondsSinceEpoch - _startedAtMs;
    try {
      await scope.api.dio.post<dynamic>(
        '/api/v1/progress/sessions/$_sessionId/answer',
        data: {
          'question_id': _question.id,
          'answer': given,
          'time_spent_ms': spent,
          'event_id': newUuidV4(),
        },
      );
    } on DioException catch (err) {
      debugPrint('answer failed: $err');
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Answer not recorded — check your connection.'),
          ),
        );
      }
      setState(() => _busy = false);
      return;
    }
    if (!mounted) return;
    setState(() {
      _busy = false;
      _answered.add(_question.id);
      _correctLast = verdict;
      _givenLast = given;
      _phase = _Phase.feedback;
    });
  }

  void _next() {
    if (_index + 1 >= _questions.length) {
      _complete();
      return;
    }
    setState(() {
      _index += 1;
      _phase = _Phase.playing;
      _restartQuestionClock();
    });
  }

  Future<void> _complete() async {
    final scope = AppScope.maybeOf(context);
    if (scope == null || _sessionId == null) return;
    setState(() => _phase = _Phase.leaving);
    try {
      final resp = await scope.api.dio.post<dynamic>(
        '/api/v1/progress/sessions/$_sessionId/complete',
      );
      final data = resp.data;
      if (!mounted) return;
      setState(() {
        _result = data is Map<String, dynamic> ? data : null;
        _phase = _Phase.done;
      });
    } catch (err) {
      debugPrint('complete failed: $err');
      if (mounted) {
        setState(() {
          _phase = _Phase.error;
          _message = 'Could not save your results — try again.';
        });
      }
    }
  }

  Future<void> _leave() async {
    final confirmed = await confirmAction(
      context,
      title: 'Leave this level?',
      message: 'Your answers so far are saved — you can resume later.',
      confirmLabel: 'Leave',
    );
    if (!confirmed || !mounted) return;
    final scope = AppScope.maybeOf(context);
    if (scope != null && _sessionId != null && _phase != _Phase.done) {
      try {
        await scope.api.dio.post<dynamic>(
          '/api/v1/progress/sessions/$_sessionId/abandon',
        );
      } catch (err) {
        debugPrint('abandon failed (session stays resumable): $err');
      }
    }
    if (mounted) context.pop();
  }

  @override
  Widget build(BuildContext context) {
    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, _) {
        if (didPop) return;
        _leave();
      },
      child: Scaffold(
        appBar: AppBar(
          title: Text(switch (_phase) {
            _Phase.done => 'Results',
            _Phase.playing || _Phase.feedback => 'Level practice',
            _ => 'Levels',
          }),
          leading: IconButton(
            icon: const Icon(Icons.close),
            onPressed: _leave,
          ),
        ),
        body: switch (_phase) {
          _Phase.loading => const Center(child: CircularProgressIndicator()),
          _Phase.leaving =>
            const Center(child: CircularProgressIndicator()),
          _Phase.locked => _InfoView(
              icon: Icons.lock_outline,
              message: _message,
              actionLabel: 'Back to levels',
              onAction: () => context.go('/levels'),
            ),
          _Phase.error => _InfoView(
              icon: Icons.error_outline,
              message: _message,
              actionLabel: 'Back to levels',
              onAction: () => context.go('/levels'),
            ),
          _Phase.done => _ResultView(result: _result),
          _Phase.feedback => _buildFeedback(),
          _Phase.playing => _buildQuestion(),
        },
      ),
    );
  }

  Widget _buildQuestion() {
    final question = _question;
    return SafeArea(
      child: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
            child: Row(
              children: [
                Text(
                  '${_index + 1} / ${_questions.length}',
                  style: Theme.of(context).textTheme.labelLarge,
                ),
                const SizedBox(width: 16),
                Expanded(
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(4),
                    child: LinearProgressIndicator(
                      value: (_index + 1) / _questions.length,
                      minHeight: 6,
                    ),
                  ),
                ),
              ],
            ),
          ),
          Expanded(
            child: ListView(
              padding: const EdgeInsets.all(16),
              children: [
                if (question.timeLimitSeconds != null &&
                    question.timeLimitSeconds! > 0) ...[
                  CountdownTimerBar(
                    seconds: question.timeLimitSeconds!,
                    onExpire: () => _submit(null),
                  ),
                  const SizedBox(height: 16),
                ],
                if (question.imageUrl != null &&
                    question.imageUrl!.isNotEmpty) ...[
                  ClipRRect(
                    borderRadius: BorderRadius.circular(12),
                    child: Image.network(
                      question.imageUrl!,
                      height: 180,
                      width: double.infinity,
                      fit: BoxFit.cover,
                      errorBuilder: (_, __, ___) => const SizedBox.shrink(),
                    ),
                  ),
                  const SizedBox(height: 12),
                ],
                Text(
                  question.statement,
                  style: Theme.of(context).textTheme.titleLarge,
                ),
                const SizedBox(height: 16),
                switch (question.type) {
                  'mcq' || 'missing_number' => Column(
                      children: [
                        for (final option in question.options)
                          ListTile(
                            leading: Icon(
                              _selectedKey == option.key
                                  ? Icons.radio_button_checked
                                  : Icons.radio_button_off,
                            ),
                            title: Text('${option.key}. ${option.text}'),
                            onTap: _busy
                                ? null
                                : () =>
                                    setState(() => _selectedKey = option.key),
                          ),
                      ],
                    ),
                  'true_false' => Row(
                      children: [
                        Expanded(
                          child: FilledButton(
                            onPressed:
                                _busy ? null : () => _submit(true),
                            child: const Text('True'),
                          ),
                        ),
                        const SizedBox(width: 16),
                        Expanded(
                          child: FilledButton(
                            onPressed:
                                _busy ? null : () => _submit(false),
                            child: const Text('False'),
                          ),
                        ),
                      ],
                    ),
                  _ => TextField(
                      controller: _textController,
                      keyboardType: const TextInputType.numberWithOptions(
                        decimal: true,
                      ),
                      decoration: const InputDecoration(
                        labelText: 'Your answer',
                      ),
                      onChanged: (_) => setState(() {}),
                      onSubmitted: (_) => _submit(_collectAnswer()),
                    ),
                },
                const SizedBox(height: 24),
                if (question.type != 'true_false')
                  FilledButton(
                    onPressed: _busy || !_canSubmit
                        ? null
                        : () => _submit(_collectAnswer()),
                    child: _busy
                        ? const SizedBox(
                            width: 18,
                            height: 18,
                            child:
                                CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Text('Submit answer'),
                  ),
                const SizedBox(height: 24),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildFeedback() {
    final scheme = Theme.of(context).colorScheme;
    final question = _question;
    final correct = _correctLast;
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Spacer(),
            Icon(
              correct ? Icons.check_circle : Icons.cancel,
              size: 72,
              color: correct ? scheme.primary : scheme.error,
            ),
            const SizedBox(height: 16),
            Center(
              child: Text(
                correct ? 'Correct!' : 'Not quite',
                style: Theme.of(context).textTheme.headlineSmall,
              ),
            ),
            if (!correct) ...[
              const SizedBox(height: 8),
              if (_givenLast != null)
                Center(
                  child: Text(
                    'You answered: ${_givenLast is bool ? (_givenLast as bool ? 'True' : 'False') : _givenLast}',
                    style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                          color: scheme.onSurfaceVariant,
                        ),
                  ),
                ),
              if (question.type == 'mcq')
                Center(
                  child: Text(
                    'The right answer is ${_correctChoiceLabel(question)}',
                    style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                          color: scheme.onSurfaceVariant,
                        ),
                  ),
                ),
            ],
            if (question.explanation != null &&
                question.explanation!.isNotEmpty) ...[
              const SizedBox(height: 20),
              Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: scheme.surfaceContainerLow,
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Text(
                  question.explanation!,
                  style: Theme.of(context).textTheme.bodyMedium,
                ),
              ),
            ],
            const Spacer(),
            FilledButton(
              onPressed: _next,
              child: Text(
                _index + 1 >= _questions.length ? 'See results' : 'Continue',
              ),
            ),
          ],
        ),
      ),
    );
  }

  String _correctChoiceLabel(QuestionModel question) {
    final keys = question.answer['option_keys'];
    final expected = keys is List && keys.isNotEmpty ? keys.first : null;
    for (final option in question.options) {
      if (option.key == expected) {
        return '${option.key}. ${option.text}';
      }
    }
    return '—';
  }
}

class _InfoView extends StatelessWidget {
  const _InfoView({
    required this.icon,
    required this.message,
    required this.actionLabel,
    required this.onAction,
  });

  final IconData icon;
  final String message;
  final String actionLabel;
  final VoidCallback onAction;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 56, color: scheme.outline),
            const SizedBox(height: 16),
            Text(
              message,
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.bodyLarge,
            ),
            const SizedBox(height: 24),
            FilledButton.tonal(onPressed: onAction, child: Text(actionLabel)),
          ],
        ),
      ),
    );
  }
}

class _ResultView extends StatelessWidget {
  const _ResultView({required this.result});

  final Map<String, dynamic>? result;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final data = result ?? const <String, dynamic>{};
    final session = data['session'] is Map<String, dynamic>
        ? data['session'] as Map<String, dynamic>
        : const <String, dynamic>{};
    final rewards = data['rewards'] is Map<String, dynamic>
        ? data['rewards'] as Map<String, dynamic>
        : const <String, dynamic>{};
    final total = (session['total_questions'] as num?)?.toInt() ?? 0;
    final correct = (session['correct_count'] as num?)?.toInt() ?? 0;
    final xp = (rewards['xp_awarded'] as num?)?.toInt() ?? 0;
    final coins = (rewards['coin_awarded'] as num?)?.toInt() ?? 0;
    final badges = data['new_badges'];
    final unlocked = data['newly_unlocked'];
    final badgeNames = <String>[
      if (badges is List)
        for (final b in badges)
          if (b is Map<String, dynamic> && b['name'] is String)
            b['name'] as String,
    ];
    final unlockedCount = unlocked is List ? unlocked.length : 0;

    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Spacer(),
            Icon(
              Icons.emoji_events,
              size: 72,
              color: xp > 0 ? scheme.tertiary : scheme.outline,
            ),
            const SizedBox(height: 16),
            Center(
              child: Text(
                '$correct / $total correct',
                style: Theme.of(context).textTheme.headlineSmall,
              ),
            ),
            const SizedBox(height: 20),
            Wrap(
              spacing: 10,
              runSpacing: 10,
              alignment: WrapAlignment.center,
              children: [
                if (xp > 0)
                  _resultChip(context, Icons.bolt, '+$xp XP'),
                if (coins > 0)
                  _resultChip(context, Icons.circle, '+$coins coins'),
                for (final name in badgeNames)
                  _resultChip(context, Icons.military_tech, name),
                if (unlockedCount > 0)
                  _resultChip(
                    context,
                    Icons.lock_open,
                    '$unlockedCount level${unlockedCount == 1 ? '' : 's'} '
                    'unlocked',
                  ),
              ],
            ),
            const Spacer(),
            FilledButton(
              onPressed: () => context.go('/levels'),
              child: const Text('Back to levels'),
            ),
          ],
        ),
      ),
    );
  }

  Widget _resultChip(BuildContext context, IconData icon, String label) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: scheme.primaryContainer,
        borderRadius: BorderRadius.circular(999),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 16, color: scheme.onPrimaryContainer),
          const SizedBox(width: 6),
          Text(
            label,
            style: Theme.of(context).textTheme.labelMedium?.copyWith(
                  color: scheme.onPrimaryContainer,
                  fontWeight: FontWeight.w600,
                ),
          ),
        ],
      ),
    );
  }
}
