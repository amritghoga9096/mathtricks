import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/core/notifications/push_service.dart';

void main() {
  test('accepts whitelisted internal routes', () {
    expect(safePushRoute('/'), '/');
    expect(safePushRoute('/categories'), '/categories');
    expect(safePushRoute('/rewards'), '/rewards');
    expect(safePushRoute('/levels'), '/levels');
    expect(safePushRoute('/activity'), '/activity');
    expect(safePushRoute('/profile'), '/profile');
    expect(safePushRoute('/node/abc-123'), '/node/abc-123');
    expect(safePushRoute('/levels/l1/play'), '/levels/l1/play');
    expect(safePushRoute('/practice/n9'), '/practice/n9');
  });

  test('drops external, malformed and unknown targets', () {
    expect(safePushRoute(null), isNull);
    expect(safePushRoute('https://evil.example/phish'), isNull);
    expect(safePushRoute('//evil.example'), isNull);
    expect(safePushRoute('javascript:alert(1)'), isNull);
    expect(safePushRoute('/definitely-not-a-route'), isNull);
    expect(safePushRoute(42), isNull);
  });
}
