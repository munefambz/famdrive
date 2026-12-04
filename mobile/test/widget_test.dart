import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:famdrive/ui/screens/auth_screen.dart';

void main() {
  testWidgets('unauthenticated users land on the FamDrive sign-in screen', (
    tester,
  ) async {
    await tester.pumpWidget(
      const ProviderScope(child: MaterialApp(home: AuthScreen())),
    );

    expect(find.text('Welcome to FamDrive.'), findsOneWidget);
    expect(
      find.text('Your family’s photos, videos and files, all in one place.'),
      findsOneWidget,
    );
    expect(find.byKey(const ValueKey('auth-submit')), findsOneWidget);
  });

  testWidgets('sign-in form validates required credentials', (tester) async {
    await tester.pumpWidget(
      const ProviderScope(child: MaterialApp(home: AuthScreen())),
    );
    await tester.ensureVisible(find.byKey(const ValueKey('auth-submit')));
    await tester.tap(find.byKey(const ValueKey('auth-submit')));
    await tester.pumpAndSettle();

    expect(find.text('Email address is required.'), findsOneWidget);
    expect(find.text('Password is required.'), findsOneWidget);
  });

  testWidgets('email and password remain independent after switching modes', (
    tester,
  ) async {
    await tester.pumpWidget(
      const ProviderScope(child: MaterialApp(home: AuthScreen())),
    );

    final createAccount = find.text('New to FamDrive? Create an account');
    await tester.ensureVisible(createAccount);
    await tester.tap(createAccount);
    await tester.pumpAndSettle();

    final emailField = find.descendant(
      of: find.byKey(const ValueKey('auth-email')),
      matching: find.byType(TextFormField),
    );
    final passwordField = find.descendant(
      of: find.byKey(const ValueKey('auth-password')),
      matching: find.byType(TextFormField),
    );

    await tester.ensureVisible(emailField);
    await tester.enterText(emailField, 'family@example.com');
    await tester.ensureVisible(passwordField);
    await tester.enterText(passwordField, 'family-password');

    expect(
      tester.widget<TextFormField>(emailField).controller!.text,
      'family@example.com',
    );
    expect(
      tester.widget<TextFormField>(passwordField).controller!.text,
      'family-password',
    );
  });
}
