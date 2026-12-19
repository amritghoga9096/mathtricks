import 'package:material_ui/material_ui.dart';

import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/shared/widgets/countdown_timer.dart';
import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/features/practice/domain/practice_models.dart';
import 'package:mathtricks_app/features/practice/presentation/practice_cubit.dart';
import 'package:mathtricks_app/features/practice/presentation/practice_state.dart';
import 'package:mathtricks_app/shared/widgets/celebration_layer.dart';
import 'package:go_router/go_router.dart';

/// One free-practice run: answering → feedback → result (D-045).
/// [cubit] injectable for widget tests.
class PracticePage extends StatefulWidget {
  const PracticePage({super.key, required this.nodeId, this.cubit});

  final String nodeId;
  final PracticeCubit? cubit;

  @override
  State<PracticePage> createState() => _PracticePageState();
}

class _PracticePageState extends State<PracticePage> {
  PracticeCubit? _owned;
  bool _started = false;

  @override
  void dispose() {
    _owned?.close();
    super.dispose();
  }

  PracticeCubit _resolve(BuildContext context) {
    if (widget.cubit != null) return widget.cubit!;
    if (_owned == null) {
      final scope = AppScope.of(context);
      _owned = PracticeCubit(scope.practice, nodeId: widget.nodeId);
    }
    return _owned!;
  }

  Future<void> _leave(PracticeCubit cubit) async {
    // confirm → abandon (frees the one-active-session slot) → back
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Leave practice?'),
        content: const Text('This session will be abandoned.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(false),
            child: const Text('Stay'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(dialogContext).pop(true),
            child: const Text('Leave'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;
    await cubit.abandon();
    if (mounted) context.go('/node/${widget.nodeId}');
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_started) return;
    _started = true;
    _resolve(context).begin();
  }

  @override
  Widget build(BuildContext context) {
    final cubit = _resolve(context);
    return BlocBuilder<PracticeCubit, PracticeState>(
      bloc: cubit,
      builder: (context, state) {
        return Scaffold(
          appBar: AppBar(
            title: switch (state.phase) {
              PracticePhase.answering ||
              PracticePhase.feedback =>
                Text(
                  'Question ${state.currentIndex + 1}'
                  ' / ${state.questions.length}',
                ),
              PracticePhase.result => const Text('Result'),
              _ => const Text('Practice'),
            },
            leading: state.phase == PracticePhase.result
                ? null
                : IconButton(
                    icon: const Icon(Icons.close),
                    onPressed: () => _leave(cubit),
                  ),
          ),
          body: Column(
            children: [
              if (state.offline) const _OfflineBanner(),
              Expanded(
                child: switch (state.phase) {
                  PracticePhase.loading =>
                    const Center(child: CircularProgressIndicator()),
                  PracticePhase.failure => _FailureView(
                      message: state.error ?? 'Something went wrong.',
                      onRetry: cubit.begin,
                      onBack: () => context.go('/node/${widget.nodeId}'),
                    ),
                  PracticePhase.answering => _AnsweringView(
                      state: state,
                      onSubmit: cubit.submitAnswer,
                    ),
                  PracticePhase.feedback => _FeedbackView(
                      state: state,
                      onNext: cubit.next,
                    ),
                  PracticePhase.readyToComplete => _FinishView(
                      state: state,
                      onFinish: cubit.complete,
                    ),
                  PracticePhase.result => _ResultView(
                      outcome: state.outcome!,
                      onDone: () => context.go('/'),
                    ),
                },
              ),
            ],
          ),
        );
      },
    );
  }
}

// ---------------------------------------------------------------------------
// Phase views
// ---------------------------------------------------------------------------

/// Provisional-run indicator (OFFLINE_SYNC_DESIGN §7).
class _OfflineBanner extends StatelessWidget {
  const _OfflineBanner();

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      color: Theme.of(context).colorScheme.tertiaryContainer,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: Text(
        'Offline — answers are saved locally and will sync automatically.',
        textAlign: TextAlign.center,
        style: Theme.of(context).textTheme.bodySmall,
      ),
    );
  }
}

class _AnsweringView extends StatelessWidget {
  const _AnsweringView({required this.state, required this.onSubmit});

  final PracticeState state;
  final void Function(dynamic answer) onSubmit;

  @override
  Widget build(BuildContext context) {
    final question = state.currentQuestion;
    if (question == null) {
      return const Center(child: Text('No question.'));
    }
    return SafeArea(
      child: Column(
        children: [
          LinearProgressIndicator(
            value: state.questions.isEmpty
                ? null
                : (state.currentIndex + 1) / state.questions.length,
          ),
          Expanded(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(16),
              child: _QuestionForm(
                key: ValueKey(question.id),
                question: question,
                onSubmit: onSubmit,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Per-question form — keyed by question id so input state resets
/// automatically when advancing.
class _QuestionForm extends StatefulWidget {
  const _QuestionForm({
    super.key,
    required this.question,
    required this.onSubmit,
  });

  final QuestionModel question;
  final void Function(dynamic answer) onSubmit;

  @override
  State<_QuestionForm> createState() => _QuestionFormState();
}

class _QuestionFormState extends State<_QuestionForm> {
  String? _selectedKey;
  final _textController = TextEditingController();

  @override
  void dispose() {
    _textController.dispose();
    super.dispose();
  }

  bool get _canSubmit => switch (widget.question.type) {
        'mcq' || 'missing_number' => _selectedKey != null,
        'true_false' => true, // buttons submit directly
        _ => _textController.text.trim().isNotEmpty,
      };

  void _submit() {
    final type = widget.question.type;
    switch (type) {
      case 'mcq':
      case 'missing_number':
        if (_selectedKey != null) widget.onSubmit(_selectedKey);
      case 'true_false':
        break; // handled by the True/False buttons
      default:
        final raw = _textController.text.trim();
        final value = double.tryParse(raw);
        widget.onSubmit(value ?? raw);
    }
  }

  @override
  Widget build(BuildContext context) {
    final question = widget.question;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Per-question countdown with audio ticks (D-169); expiry
        // auto-submits whatever is selected (an empty answer scores 0).
        if (question.timeLimitSeconds != null &&
            question.timeLimitSeconds! > 0) ...[
          CountdownTimerBar(
            seconds: question.timeLimitSeconds!,
            onExpire: () => widget.onSubmit(null),
          ),
          const SizedBox(height: 16),
        ],
        if (question.imageUrl != null && question.imageUrl!.isNotEmpty) ...[
          ClipRRect(
            borderRadius: BorderRadius.circular(12),
            child: Image.network(
              question.imageUrl!,
              height: 180,
              width: double.infinity,
              fit: BoxFit.cover,
              // Offline-first: a dead image link degrades to no image.
              errorBuilder: (_, __, ___) => const SizedBox.shrink(),
            ),
          ),
          const SizedBox(height: 12),
        ],
        if (question.hint != null && question.hint!.isNotEmpty) ...[
          Text(
            'Hint: ${question.hint!}',
            style: Theme.of(context).textTheme.bodySmall,
          ),
          const SizedBox(height: 8),
        ],
        Text(
          question.statement,
          style: Theme.of(context).textTheme.titleLarge,
        ),
        const SizedBox(height: 24),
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
                    onTap: () =>
                        setState(() => _selectedKey = option.key),
                  ),
              ],
            ),
          'true_false' => Row(
              children: [
                Expanded(
                  child: FilledButton(
                    onPressed: () => widget.onSubmit(true),
                    child: const Text('True'),
                  ),
                ),
                const SizedBox(width: 16),
                Expanded(
                  child: FilledButton(
                    onPressed: () => widget.onSubmit(false),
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
              onSubmitted: (_) => _submit(),
            ),
        },
        const SizedBox(height: 24),
        if (question.type != 'true_false')
          FilledButton(
            onPressed: _canSubmit ? _submit : null,
            child: const Text('Submit answer'),
          ),
      ],
    );
  }
}

class _FeedbackView extends StatelessWidget {
  const _FeedbackView({required this.state, required this.onNext});

  final PracticeState state;
  final VoidCallback onNext;

  @override
  Widget build(BuildContext context) {
    final verdict = state.currentVerdict;
    final question = state.currentQuestion;
    final correct = verdict?.isCorrect ?? false;
    // One burst per correct answer (D-161); the layer fires on the rise
    // of `autofire`, and the animation is finite so tests can settle.
    return CelebrationLayer(
      autofire: correct,
      child: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Spacer(),
              Icon(
                correct ? Icons.check_circle : Icons.cancel,
                size: 72,
                color: correct ? Colors.green : Colors.red,
              ),
              const SizedBox(height: 16),
              Text(
                correct ? 'Correct!' : 'Not quite',
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.headlineSmall,
              ),
              if (question?.explanation != null) ...[
                const SizedBox(height: 16),
                Text(
                  question!.explanation!,
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.bodyMedium,
                ),
              ],
              const Spacer(),
              FilledButton(
                onPressed: onNext,
                child: Text(state.isLast ? 'Finish' : 'Next question'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _FinishView extends StatelessWidget {
  const _FinishView({required this.state, required this.onFinish});

  final PracticeState state;
  final VoidCallback onFinish;

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Spacer(),
            const Icon(Icons.flag_outlined, size: 72),
            const SizedBox(height: 16),
            Text(
              'All ${state.questions.length} questions answered',
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.titleLarge,
            ),
            if (state.error != null) ...[
              const SizedBox(height: 12),
              Text(
                state.error!,
                textAlign: TextAlign.center,
                style: TextStyle(
                  color: Theme.of(context).colorScheme.error,
                ),
              ),
            ],
            const Spacer(),
            FilledButton(
              onPressed: onFinish,
              child: const Text('Finish session'),
            ),
          ],
        ),
      ),
    );
  }
}

class _ResultView extends StatelessWidget {
  const _ResultView({required this.outcome, required this.onDone});

  final SessionOutcome outcome;
  final VoidCallback onDone;

  @override
  Widget build(BuildContext context) {
    final session = outcome.session;
    final badges = outcome.newBadges
        .map((key) => key.contains(':') ? key.split(':').last : key)
        .toList();
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Spacer(),
            Text(
              '${outcome.accuracy.toStringAsFixed(0)}% accuracy',
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.headlineMedium,
            ),
            const SizedBox(height: 8),
            Text(
              '${session.correctCount} of ${session.answered} correct',
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.bodyLarge,
            ),
            const SizedBox(height: 24),
            Wrap(
              alignment: WrapAlignment.center,
              spacing: 16,
              runSpacing: 8,
              children: [
                _RewardChip(
                  icon: Icons.bolt,
                  label: '+${outcome.xpAwarded} XP',
                ),
                _RewardChip(
                  icon: Icons.monetization_on_outlined,
                  label: '+${outcome.coinAwarded} coins',
                ),
                if (outcome.xpBalance != null)
                  _RewardChip(
                    icon: Icons.savings_outlined,
                    label: '${outcome.xpBalance} XP total',
                  ),
              ],
            ),
            if (badges.isNotEmpty) ...[
              const SizedBox(height: 16),
              Text(
                'New: ${badges.join(', ')}',
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ],
            const Spacer(),
            FilledButton(
              onPressed: onDone,
              child: const Text('Done'),
            ),
          ],
        ),
      ),
    );
  }
}

class _RewardChip extends StatelessWidget {
  const _RewardChip({required this.icon, required this.label});

  final IconData icon;
  final String label;

  @override
  Widget build(BuildContext context) {
    return Chip(
      avatar: Icon(icon, size: 18),
      label: Text(label),
    );
  }
}

class _FailureView extends StatelessWidget {
  const _FailureView({
    required this.message,
    required this.onRetry,
    required this.onBack,
  });

  final String message;
  final VoidCallback onRetry;
  final VoidCallback onBack;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(message, textAlign: TextAlign.center),
            const SizedBox(height: 16),
            FilledButton(onPressed: onRetry, child: const Text('Retry')),
            const SizedBox(height: 8),
            TextButton(onPressed: onBack, child: const Text('Back')),
          ],
        ),
      ),
    );
  }
}
