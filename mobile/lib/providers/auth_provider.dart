import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/errors/exceptions.dart';
import '../data/models/auth_response.dart';
import '../data/models/user_model.dart';
import '../data/repositories/auth_repository.dart';
import '../data/services/storage_service.dart';
import 'core_providers.dart';

enum AuthStatus { unknown, authenticated, unauthenticated }

class AuthState {
  const AuthState({
    this.status = AuthStatus.unknown,
    this.user,
    this.error,
    this.busy = false,
  });

  final AuthStatus status;
  final User? user;
  final String? error;
  final bool busy;

  bool get isAuthenticated => status == AuthStatus.authenticated;
  bool get isKnown => status != AuthStatus.unknown;
  bool get isAdmin => user?.isAdmin ?? false;

  static const unknown = AuthState();
  static const unauthenticated = AuthState(status: AuthStatus.unauthenticated);

  AuthState authenticated(User user) =>
      AuthState(status: AuthStatus.authenticated, user: user);

  AuthState copyWith({
    AuthStatus? status,
    User? user,
    String? error,
    bool clearError = false,
    bool? busy,
  }) {
    return AuthState(
      status: status ?? this.status,
      user: user ?? this.user,
      error: clearError ? null : error ?? this.error,
      busy: busy ?? this.busy,
    );
  }
}

class AuthNotifier extends StateNotifier<AuthState> {
  AuthNotifier(this._repository, this._storage) : super(AuthState.unknown);

  final AuthRepository _repository;
  final StorageService _storage;

  Future<void> bootstrap() async {
    if (!await _storage.hasTokens) {
      if (mounted) state = AuthState.unauthenticated;
      return;
    }
    try {
      final user = await _repository.me();
      if (mounted) state = state.authenticated(user);
    } catch (_) {
      await _storage.clearTokens();
      if (mounted) state = AuthState.unauthenticated;
    }
  }

  Future<User?> login(String email, String password) async {
    state = state.copyWith(busy: true, clearError: true);
    try {
      final auth = await _repository.login(email: email, password: password);
      if (mounted) state = state.authenticated(auth.user);
      return auth.user;
    } on AppException catch (e) {
      if (mounted) state = state.copyWith(error: e.message);
      return null;
    } finally {
      if (mounted) state = state.copyWith(busy: false);
    }
  }

  Future<User?> register({
    required String fullName,
    required String email,
    required String password,
    required String confirmPassword,
    String? invitationCode,
  }) async {
    if (password != confirmPassword) {
      state = state.copyWith(
        error: 'Passwords do not match.',
        busy: false,
      );
      return null;
    }
    state = state.copyWith(busy: true, clearError: true);
    try {
      final AuthResponse auth = await _repository.register(
        fullName: fullName,
        email: email,
        password: password,
        invitationCode: invitationCode,
      );
      if (mounted) state = state.authenticated(auth.user);
      return auth.user;
    } on AppException catch (e) {
      if (mounted) state = state.copyWith(error: e.message);
      return null;
    } finally {
      if (mounted) state = state.copyWith(busy: false);
    }
  }

  Future<String?> forgotPassword(String email) async {
    state = state.copyWith(busy: true, clearError: true);
    try {
      final message = await _repository.forgotPassword(email);
      return message;
    } on AppException catch (e) {
      if (mounted) state = state.copyWith(error: e.message);
      return null;
    } finally {
      if (mounted) state = state.copyWith(busy: false);
    }
  }

  Future<void> refreshUser() async {
    try {
      final user = await _repository.me();
      if (mounted) state = state.copyWith(user: user);
    } on AppException catch (e) {
      if (e is UnauthorizedException) {
        await logout();
      }
    }
  }

  Future<void> logout() async {
    state = AuthState.unauthenticated;
    await _repository.logout();
  }

  void clearError() {
    if (mounted) state = state.copyWith(clearError: true);
  }
}

final authProvider =
    StateNotifierProvider<AuthNotifier, AuthState>((ref) {
  return AuthNotifier(
    ref.watch(authRepositoryProvider),
    ref.watch(storageServiceProvider),
  );
});

final currentUserProvider = Provider<User?>((ref) => ref.watch(authProvider).user);
final isAuthenticatedProvider =
    Provider<bool>((ref) => ref.watch(authProvider).isAuthenticated);

final onboardingCompleteProvider = FutureProvider<bool>((ref) async {
  return ref.watch(storageServiceProvider).isOnboarded();
});

final previewHeadersProvider =
    FutureProvider<Map<String, String>>((ref) async {
  ref.watch(authProvider);
  return ref.watch(apiClientProvider).previewHeaders();
});
