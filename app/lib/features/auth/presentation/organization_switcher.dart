import 'package:material_ui/material_ui.dart';

import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/features/auth/domain/organization.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_state.dart';

/// AppBar action that shows the tenant a teacher is working in and lets them
/// switch (Phase 17, D-076).
///
/// Hidden entirely for a learner with no organization: an empty switcher is
/// noise, and most users are exactly that. A single membership is shown as a
/// static label rather than a one-item menu — the information matters, the
/// interaction would not.
class OrganizationSwitcherAction extends StatelessWidget {
  const OrganizationSwitcherAction({super.key, this.auth});

  /// Injectable for widget tests; production reads AppScope.
  final AuthCubit? auth;

  @override
  Widget build(BuildContext context) {
    final cubit = auth ?? AppScope.maybeOf(context)?.auth;
    if (cubit == null) return const SizedBox.shrink();

    return BlocBuilder<AuthCubit, AuthState>(
      bloc: cubit,
      builder: (context, state) {
        if (state.organizations.isEmpty) return const SizedBox.shrink();

        final active = state.activeOrganization;
        if (!state.canSwitchOrganization) {
          return Padding(
            padding: const EdgeInsets.symmetric(horizontal: 12),
            child: Center(
              child: Text(
                active?.name ?? state.organizations.first.name,
                style: Theme.of(context).textTheme.labelMedium,
                overflow: TextOverflow.ellipsis,
              ),
            ),
          );
        }

        return PopupMenuButton<String>(
          tooltip: 'Switch organization',
          icon: const Icon(Icons.school_outlined),
          onSelected: (value) => cubit.selectOrganization(
            value == _platformValue ? null : value,
          ),
          itemBuilder: (context) => [
            for (final org in state.organizations)
              PopupMenuItem<String>(
                value: org.id,
                child: _OrgTile(org: org, selected: org.id == active?.id),
              ),
            const PopupMenuDivider(),
            PopupMenuItem<String>(
              value: _platformValue,
              child: _OrgTile(
                org: null,
                selected: active == null,
                label: 'Platform content',
              ),
            ),
          ],
        );
      },
    );
  }

  static const _platformValue = '__platform__';
}

class _OrgTile extends StatelessWidget {
  const _OrgTile({required this.org, required this.selected, this.label});

  final OrganizationMembership? org;
  final bool selected;
  final String? label;

  @override
  Widget build(BuildContext context) {
    final text = label ?? org?.name ?? '';
    // A suspended tenant is listed but visibly inert: hiding it would make a
    // teacher think their school vanished.
    final suffix = org == null || !org!.isSuspended
        ? ''
        : ' (suspended)';
    return Row(
      children: [
        Icon(
          selected ? Icons.check : Icons.circle_outlined,
          size: 18,
        ),
        const SizedBox(width: 8),
        Flexible(
          child: Text(
            '$text$suffix',
            overflow: TextOverflow.ellipsis,
            style: org?.isSuspended == true
                ? TextStyle(color: Theme.of(context).disabledColor)
                : null,
          ),
        ),
      ],
    );
  }
}
