/// Typed API failure — features never touch raw Dio errors.
class AppException implements Exception {
  const AppException(
    this.code,
    this.message, {
    this.statusCode,
    this.details,
  });

  /// Machine-readable code, e.g. `invalid_credentials`, `level_locked`.
  final String code;
  final String message;
  final int? statusCode;

  /// Server-provided extra context (e.g. `session_id` on 409).
  final Object? details;

  @override
  String toString() => 'AppException($code): $message';
}
