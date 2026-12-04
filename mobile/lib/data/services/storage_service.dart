import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../core/constants/app_constants.dart';
import '../../core/errors/exceptions.dart';

/// Small abstraction so API code can be tested without a platform channel.
abstract class SecureTokenStore {
  Future<String?> read(String key);
  Future<void> write(String key, String value);
  Future<void> delete(String key);
  Future<void> deleteAll();
}

class SystemTokenStore implements SecureTokenStore {
  SystemTokenStore({FlutterSecureStorage? storage})
      : _storage = storage ?? const FlutterSecureStorage();

  final FlutterSecureStorage _storage;

  @override
  Future<String?> read(String key) => _storage.read(key: key);

  @override
  Future<void> write(String key, String value) =>
      _storage.write(key: key, value: value);

  @override
  Future<void> delete(String key) => _storage.delete(key: key);

  @override
  Future<void> deleteAll() => _storage.deleteAll();
}

/// In-memory implementation used by unit tests.
class MemoryTokenStore implements SecureTokenStore {
  final Map<String, String> _values = {};

  @override
  Future<String?> read(String key) async => _values[key];

  @override
  Future<void> write(String key, String value) async => _values[key] = value;

  @override
  Future<void> delete(String key) async => _values.remove(key);

  @override
  Future<void> deleteAll() async => _values.clear();
}

class StorageService {
  StorageService({SecureTokenStore? tokenStore, SharedPreferences? prefs})
      : _tokens = tokenStore ?? SystemTokenStore(),
        _prefs = prefs;

  final SecureTokenStore _tokens;
  SharedPreferences? _prefs;

  Future<SharedPreferences> get prefs async =>
      _prefs ??= await SharedPreferences.getInstance();

  Future<String?> get accessToken => _read(AppConstants.accessTokenKey);
  Future<String?> get refreshToken => _read(AppConstants.refreshTokenKey);

  Future<bool> get hasTokens async =>
      (await accessToken) != null && (await refreshToken) != null;

  Future<void> saveTokens({
    required String accessToken,
    required String refreshToken,
  }) async {
    try {
      await _tokens.write(AppConstants.accessTokenKey, accessToken);
      await _tokens.write(AppConstants.refreshTokenKey, refreshToken);
    } catch (e) {
      throw LocalStorageException('Could not save your session on this device.');
    }
  }

  Future<void> clearTokens() async {
    try {
      await _tokens.delete(AppConstants.accessTokenKey);
      await _tokens.delete(AppConstants.refreshTokenKey);
    } catch (_) {
      // Clearing local state must never prevent sign-out.
    }
  }

  Future<void> clearAll() async {
    await clearTokens();
    try {
      await _tokens.deleteAll();
    } catch (_) {}
  }

  Future<bool> isOnboarded() async {
    final values = await prefs;
    return values.getBool(AppConstants.onboardingKey) ?? false;
  }

  Future<void> setOnboarded() async {
    final values = await prefs;
    await values.setBool(AppConstants.onboardingKey, true);
  }

  Future<String?> _read(String key) async {
    try {
      return await _tokens.read(key);
    } catch (_) {
      return null;
    }
  }
}
