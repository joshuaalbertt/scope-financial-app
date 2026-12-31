import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:scope_app/main.dart';
import 'package:scope_app/api.dart';
import 'package:scope_app/money.dart';

Future<void> tap(WidgetTester tester, String text) async {
  final finder = find.text(text).last;
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

void main() {
  setUp(() => FlutterSecureStorage.setMockInitialValues({}));
  test('currency display preserves exact digits and local separators', () {
    expect(displayMoney('IDR', '0.00'), 'Rp0');
    expect(displayMoney('IDR', '00500000.5'), 'Rp500.000,50');
    expect(displayMoney('IDR', '-1000000.01'), '-Rp1.000.000,01');
    expect(
      displayMoney('USD', '92233720368547758.07'),
      'USD 92,233,720,368,547,758.07',
    );
    expect(displayMoney('IDR', '500.000'), isNull);
    expect(displayMoney('IDR', 'Rp500.000'), isNull);
  });

  testWidgets('small phone reaches login, register and recovery', (
    tester,
  ) async {
    tester.view.devicePixelRatio = 1;
    tester.view.physicalSize = const Size(320, 568);
    addTearDown(tester.view.reset);
    await tester.pumpWidget(const Scope());
    await tester.pumpAndSettle();
    expect(find.text('Scope'), findsOneWidget);
    await tap(tester, 'Get started');
    await tap(tester, 'Create account');
    expect(find.text('Registration token'), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tap(tester, 'Forgot password?');
    expect(find.text('Recovery code'), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('Welcome back'), findsOneWidget);
  });

  testWidgets('login, preserve draft on retry, then view member and logout', (
    tester,
  ) async {
    final keys = <String>[];
    final workspace = {
      'name': 'Together',
      'id': 1,
      'kind': 'shared',
      'role': 'owner',
      'balance': '500000.00',
      'currency': 'IDR',
    };
    final client = MockClient((r) async {
      final path = r.url.path;
      if (path == '/api/v1/auth/login') {
        return http.Response(
          jsonEncode({'access_token': 'synthetic-session'}),
          200,
        );
      }
      expect(r.headers['authorization'], 'Bearer synthetic-session');
      if (path == '/api/v1/workspaces' && r.method == 'POST') {
        final body = jsonDecode(r.body);
        expect(body['opening_balance'], '500000');
        expect(body['currency'], 'IDR');
        keys.add(r.headers['idempotency-key']!);
        if (keys.length == 1) {
          throw http.ClientException('connection interrupted');
        }
        return http.Response(jsonEncode(workspace), 201);
      }
      if (path == '/api/v1/workspaces/1/memberships') {
        return http.Response(
          jsonEncode([
            {
              'display_name': 'Alex',
              'role': 'owner',
              'status': 'active',
              'balance': '500000.00',
            },
          ]),
          200,
        );
      }
      if (path == '/api/v1/auth/logout') {
        return http.Response('{}', 200);
      }
      expect(path, '/api/v1/workspaces');
      return http.Response(jsonEncode(keys.isEmpty ? [] : [workspace]), 200);
    });
    await tester.pumpWidget(Scope(api: ScopeApi(client: client)));
    await tester.pumpAndSettle();
    await tap(tester, 'Get started');
    await tester.enterText(
      find.byKey(const ValueKey('Email')),
      'alex@example.org',
    );
    await tester.enterText(find.byKey(const ValueKey('Password')), newKey());
    await tap(tester, 'Sign in');
    await tap(tester, 'Create workspace');
    await tester.enterText(
      find.byKey(const ValueKey('Workspace name')),
      'Together',
    );
    await tester.enterText(
      find.byKey(const ValueKey('Opening balance')),
      '500000',
    );
    await tap(tester, 'Create workspace');
    expect(find.textContaining('Could not confirm'), findsOneWidget);
    await tap(tester, 'Create workspace');
    expect(keys.length, 2);
    expect(keys.first, keys.last);
    await tap(tester, 'Together');
    expect(find.text('Alex'), findsOneWidget);
    expect(find.text('Cash balance · Rp500.000'), findsOneWidget);
    expect(find.text('Rp500.000'), findsOneWidget);
    await tap(tester, 'Done');
    await tap(tester, 'Sign out');
    expect(find.text('Welcome back'), findsOneWidget);
  });

  testWidgets(
    'register, save code, join, sign out and recover on a short screen',
    (tester) async {
      tester.view.devicePixelRatio = 1;
      tester.view.physicalSize = const Size(320, 568);
      addTearDown(tester.view.reset);
      var joined = false;
      final email = 'member@example.org';
      final password = newKey();
      final token = newKey();
      final recovery = newKey();
      final replacement = newKey();
      final session = newKey();
      final client = MockClient((req) async {
        final path = req.url.path;
        if (path == '/api/v1/auth/register') {
          expect(req.headers['authorization'], isNull);
          expect(jsonDecode(req.body), {
            'username': 'member',
            'display_name': 'Member',
            'email': email,
            'password': password,
            'invitation_token': token,
          });
          return http.Response(
            jsonEncode({'access_token': session, 'recovery_code': recovery}),
            201,
          );
        }
        if (path == '/api/v1/auth/recover') {
          expect(req.headers['authorization'], isNull);
          expect(jsonDecode(req.body)['recovery_code'], recovery);
          expect(jsonDecode(req.body)['new_password'], isNot(password));
          return http.Response(jsonEncode({'recovery_code': replacement}), 200);
        }
        expect(req.headers['authorization'], 'Bearer $session');
        if (path == '/api/v1/workspace-invitations/redeem') {
          expect(jsonDecode(req.body), {'code': '002345'});
          joined = true;
          return http.Response('{}', 200);
        }
        if (path == '/api/v1/auth/logout') return http.Response('{}', 200);
        expect(path, '/api/v1/workspaces');
        return http.Response(
          jsonEncode([
            if (joined)
              {
                'id': 2,
                'kind': 'shared',
                'name': 'Together',
                'role': 'viewer',
                'currency': 'IDR',
                'balance': '0.00',
              },
          ]),
          200,
        );
      });
      Future<void> fill(String name, String value) async {
        final field = find.byKey(ValueKey(name));
        await tester.ensureVisible(field);
        await tester.enterText(field, value);
        await tester.pumpAndSettle();
      }

      await tester.pumpWidget(Scope(api: ScopeApi(client: client)));
      await tester.pumpAndSettle();
      await tap(tester, 'Get started');
      await tap(tester, 'Create account');
      await fill('Registration token', token);
      await fill('Display name', 'Member');
      await fill('Username', 'member');
      await fill('Email', email);
      await fill('Password', password);
      tester.view.viewInsets = const FakeViewPadding(bottom: 220);
      await tester.pumpAndSettle();
      await tap(tester, 'Create account');
      tester.view.resetViewInsets();
      await tester.pumpAndSettle();
      expect(find.text(recovery), findsOneWidget);
      await tap(tester, 'I saved my code');
      expect(find.text(recovery), findsNothing);
      await tap(tester, 'Join with code');
      await fill('Invitation code', '002345');
      await tap(tester, 'Join workspace');
      expect(find.text('Together'), findsOneWidget);
      await tap(tester, 'Sign out');
      await tap(tester, 'Forgot password?');
      await fill('Email', email);
      await fill('Recovery code', recovery);
      await fill('Password', newKey());
      await tap(tester, 'Reset password');
      expect(find.text(replacement), findsOneWidget);
      await tap(tester, 'I saved my code');
      expect(find.text(replacement), findsNothing);
      expect(find.text('Welcome back'), findsOneWidget);
    },
  );

  test('reject plaintext remote endpoint', () async {
    final api = ScopeApi(base: 'http://example.org');
    await expectLater(api.call('/me'), throwsA(isA<ApiError>()));
    api.close();
  });
}
