import 'package:material_ui/material_ui.dart';

/// Confirmation popup for destructive actions (D-167).
///
/// Same shape as the practice page's "Leave practice?" dialog: the caller
/// awaits the result and only proceeds on an explicit `true`. Returning
/// `false` also covers a dismissed (tapped-outside) dialog — a destructive
/// action must never run by accident.
Future<bool> confirmAction(
  BuildContext context, {
  required String title,
  required String message,
  String confirmLabel = 'Confirm',
  String cancelLabel = 'Cancel',
}) async {
  final result = await showDialog<bool>(
    context: context,
    builder: (dialogContext) => AlertDialog(
      title: Text(title),
      content: Text(message),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(dialogContext).pop(false),
          child: Text(cancelLabel),
        ),
        FilledButton(
          onPressed: () => Navigator.of(dialogContext).pop(true),
          child: Text(confirmLabel),
        ),
      ],
    ),
  );
  return result ?? false;
}
