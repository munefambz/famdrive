import 'package:firebase_auth/firebase_auth.dart' as firebase;

import '../../core/errors/exceptions.dart';
import '../models/auth_response.dart';
import '../models/user_model.dart';
import '../services/api_client.dart';
import '../services/storage_service.dart';
import '../../core/api/api_endpoints.dart';

class AuthRepository {
  const AuthRepository(
    this._api,
    this._storage, {
    firebase.FirebaseAuth? firebaseAuth,
  }) : _firebaseAuth = firebaseAuth;

  final ApiClient _api;
  final StorageService _storage;
  final firebase.FirebaseAuth? _firebaseAuth;

  firebase.FirebaseAuth get _auth =>
      _firebaseAuth ?? firebase.FirebaseAuth.instance;

  Future<AuthResponse> login({
    required String email,
    required String password,
  }) async {
    try {
      final credential = await _auth.signInWithEmailAndPassword(
        email: email.trim().toLowerCase(),
        password: password,
      );
      final user = credential.user;
      if (user == null) throw const UnauthorizedException();
      return await _createApiSession(user);
    } on firebase.FirebaseAuthException catch (error) {
      throw _firebaseException(error);
    }
  }

  Future<AuthResponse> register({
    required String fullName,
    required String email,
    required String password,
    String? invitationCode,
  }) async {
    try {
      final credential = await _auth.createUserWithEmailAndPassword(
        email: email.trim().toLowerCase(),
        password: password,
      );
      final user = credential.user;
      if (user == null) throw const UnauthorizedException();
      await user.updateDisplayName(fullName.trim());
      return await _createApiSession(
        user,
        fullName: fullName.trim(),
        invitationCode: invitationCode,
      );
    } on firebase.FirebaseAuthException catch (error) {
      throw _firebaseException(error);
    }
  }

  Future<String> forgotPassword(String email) async {
    try {
      await _auth.sendPasswordResetEmail(email: email.trim().toLowerCase());
    } on firebase.FirebaseAuthException catch (error) {
      throw _firebaseException(error);
    }
    return 'If that email is registered, a reset link is on its way.';
  }

  Future<User> me() async {
    final response = await _api.get<Map<String, dynamic>>(ApiEndpoints.me);
    return User.fromJson(asMap(response.data));
  }

  Future<void> logout() async {
    final refreshToken = await _storage.refreshToken;
    if (refreshToken != null && refreshToken.isNotEmpty) {
      try {
        await _api.post(
          ApiEndpoints.logout,
          data: {'refresh_token': refreshToken},
        );
      } catch (_) {
        // Local sign-out must always succeed, even when offline.
      }
    }
    await _storage.clearTokens();
    try {
      await _auth.signOut();
    } on firebase.FirebaseAuthException catch (error) {
      throw _firebaseException(error);
    }
  }

  Future<AuthResponse> _createApiSession(
    firebase.User user, {
    String? fullName,
    String? invitationCode,
  }) async {
    final idToken = await user.getIdToken();
    if (idToken == null || idToken.isEmpty) {
      throw const UnauthorizedException('Could not get a Firebase session.');
    }
    final response = await _api.post<Map<String, dynamic>>(
      ApiEndpoints.firebaseSession,
      data: {
        'id_token': idToken,
        if (fullName != null) 'full_name': fullName,
        if (invitationCode != null && invitationCode.trim().isNotEmpty)
          'invitation_code': invitationCode.trim(),
      },
      skipAuth: true,
    );
    final auth = AuthResponse.fromJson(asMap(response.data));
    await _storage.saveTokens(
      accessToken: auth.accessToken,
      refreshToken: auth.refreshToken,
    );
    return auth;
  }

  AppException _firebaseException(firebase.FirebaseAuthException error) {
    return switch (error.code) {
      'email-already-in-use' => const ConflictException(
          'An account already exists for that email. Sign in instead.',
        ),
      'invalid-email' => const ValidationException(
          'Enter a valid email address.',
        ),
      'weak-password' => const ValidationException(
          'Use a stronger password.',
        ),
      'user-not-found' || 'wrong-password' || 'invalid-credential' =>
        const UnauthorizedException('Invalid email or password.'),
      'network-request-failed' => const NetworkException(
          'Could not connect to Firebase. Check your connection and try again.',
        ),
      'too-many-requests' => const AppException(
          'Too many attempts. Please wait a while and try again.',
        ),
      'user-disabled' => const ForbiddenException(
          'This account has been disabled.',
        ),
      'operation-not-allowed' => const AppException(
          'Email and password sign-in is not enabled for this project.',
        ),
      _ => const AppException(
          'Firebase authentication failed. Please try again.',
        ),
    };
  }
}
