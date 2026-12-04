import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/constants/app_constants.dart';
import '../core/theme/app_theme.dart';
import '../providers/auth_provider.dart';
import 'screens/auth_screen.dart';
import 'screens/home_screen.dart';

class FamDriveApp extends ConsumerStatefulWidget {
  const FamDriveApp({super.key});

  @override
  ConsumerState<FamDriveApp> createState() => _FamDriveAppState();
}

class _FamDriveAppState extends ConsumerState<FamDriveApp> {
  @override
  void initState() {
    super.initState();
    unawaited(ref.read(authProvider.notifier).bootstrap());
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authProvider);

    return MaterialApp(
      title: AppConstants.appName,
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light,
      home: switch (auth.status) {
        AuthStatus.unknown => const _StartupScreen(),
        AuthStatus.unauthenticated => const AuthScreen(),
        AuthStatus.authenticated => const HomeScreen(),
      },
    );
  }
}

class _StartupScreen extends StatelessWidget {
  const _StartupScreen();

  @override
  Widget build(BuildContext context) {
    return const Scaffold(body: Center(child: CircularProgressIndicator()));
  }
}
