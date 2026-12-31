import 'package:flutter_test/flutter_test.dart';
import 'package:scope_app/main.dart';

void main() {
  testWidgets('boots without credentials', (tester) async {
    await tester.pumpWidget(const Scope());
    expect(find.text('Scope'), findsOneWidget);
  });
}
