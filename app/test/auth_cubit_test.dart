import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_state.dart';
import 'helpers/fakes.dart';

void main() {
  late FakeAuthRepository repo;
  late AuthCubit cubit;

  setUp(() {
    repo = FakeAuthRepository();
    cubit = AuthCubit(repo);
  });

  tearDown(() => cubit.close());

  test('starts unknown, bootstrap without session → unauthenticated',
      () async {
    expect(cubit.state.status, AuthStatus.unknown);
    await cubit.bootstrap();
    expect(cubit.state.status, AuthStatus.unauthenticated);
    expect(repo.calls, contains('restore'));
  });

  test('bootstrap with stored session → authenticated + user', () async {
    repo.session = FakeAuthRepository.testUser;
    await cubit.bootstrap();
    expect(cubit.state.status, AuthStatus.authenticated);
    expect(cubit.state.user?.email, 'student@example.com');
  });

  test('login success → authenticated with returned user', () async {
    await cubit.bootstrap();
    final ok = await cubit.login(
      email: 'student@example.com',
      password: 'pw',
    );
    expect(ok, isTrue);
    expect(cubit.state.status, AuthStatus.authenticated);
    expect(cubit.state.submitting, isFalse);
    expect(cubit.state.error, isNull);
  });

  test('login failure keeps unauthenticated and surfaces the message',
      () async {
    await cubit.bootstrap();
    repo.nextError = const AppException(
      'unauthorized',
      'Invalid email or password',
      statusCode: 401,
    );
    final ok = await cubit.login(email: 'x@y.z', password: 'bad');
    expect(ok, isFalse);
    expect(cubit.state.status, AuthStatus.unauthenticated);
    expect(cubit.state.error, 'Invalid email or password');
    expect(cubit.state.submitting, isFalse);
  });

  test('register success sets the server notice (no auto-login)',
      () async {
    await cubit.bootstrap();
    final ok = await cubit.register(
      email: 'new@x.y',
      password: 'longenough1A',
      displayName: 'New Student',
    );
    expect(ok, isTrue);
    expect(cubit.state.status, AuthStatus.unauthenticated);
    expect(cubit.state.notice, contains('verify your email'));
    expect(repo.calls, contains('register:New Student'));
  });

  test('register failure surfaces the server error', () async {
    await cubit.bootstrap();
    repo.nextError = const AppException(
      'email_exists',
      'An account with this email already exists',
      statusCode: 409,
    );
    final ok = await cubit.register(
      email: 'dup@x.y',
      password: 'longenough1A',
      displayName: 'Dup',
    );
    expect(ok, isFalse);
    expect(cubit.state.error, 'An account with this email already exists');
  });

  test('logout clears to unauthenticated', () async {
    repo.session = FakeAuthRepository.testUser;
    await cubit.bootstrap();
    await cubit.logout();
    expect(cubit.state.status, AuthStatus.unauthenticated);
    expect(cubit.state.user, isNull);
    expect(repo.calls, contains('logout'));
  });
}
