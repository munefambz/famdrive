import 'dart:convert';
import 'dart:io';

import 'package:dio/dio.dart';

import '../../core/api/api_endpoints.dart';
import '../../core/constants/app_constants.dart';
import '../../core/errors/api_error.dart';
import '../../core/errors/exceptions.dart';
import '../models/auth_response.dart';
import 'storage_service.dart';

typedef ProgressCallback = void Function(int count, int total);

/// Single Dio entry point: attaches the Bearer token, refreshes once on 401
/// (single-flight), and converts transport errors into [AppException]s.
class ApiClient {
  ApiClient({required StorageService storage, String? baseUrl, Dio? dio})
    : _storage = storage,
      _baseUrl = baseUrl ?? AppConstants.apiBaseUrl {
    _dio = dio ?? Dio(_baseOptions());
    if (_dio.options.baseUrl.isEmpty ||
        _dio.options.baseUrl == 'http://localhost') {
      _dio.options.baseUrl = _baseUrl;
    }
    _dio.interceptors.add(
      InterceptorsWrapper(onRequest: _onRequest, onError: _onError),
    );
    _refreshDio = Dio(_baseOptions()..extra.clear());
  }

  final StorageService _storage;
  final String _baseUrl;
  late final Dio _dio;
  late final Dio _refreshDio;
  Future<String>? _refreshing;

  String get baseUrl => _baseUrl;

  BaseOptions _baseOptions() => BaseOptions(
    baseUrl: _baseUrl,
    connectTimeout: AppConstants.connectTimeout,
    receiveTimeout: AppConstants.receiveTimeout,
    sendTimeout: AppConstants.receiveTimeout,
    headers: const {'Accept': 'application/json'},
  );

  Future<void> _onRequest(
    RequestOptions options,
    RequestInterceptorHandler handler,
  ) async {
    if (options.extra['skipAuth'] != true) {
      final token = await _storage.accessToken;
      if (token != null && token.isNotEmpty) {
        options.headers['Authorization'] = 'Bearer $token';
      }
    }
    handler.next(options);
  }

  Future<void> _onError(
    DioException error,
    ErrorInterceptorHandler handler,
  ) async {
    final request = error.requestOptions;
    final path = request.path;
    final canRefresh =
        request.extra['skipAuth'] != true &&
        request.extra['retried'] != true &&
        !_isPublicAuthPath(path);

    if (error.response?.statusCode == 401 && canRefresh) {
      try {
        final token = await refreshAccessToken();
        request.headers['Authorization'] = 'Bearer $token';
        request.extra['retried'] = true;
        handler.resolve(await _dio.fetch<dynamic>(request));
        return;
      } catch (_) {
        await _storage.clearTokens();
      }
    }
    handler.next(
      DioException(
        requestOptions: request,
        response: error.response,
        type: error.type,
        error: mapDioException(error),
      ),
    );
  }

  static bool _isPublicAuthPath(String path) {
    return path == ApiEndpoints.login ||
        path == ApiEndpoints.register ||
        path == ApiEndpoints.refresh ||
        path == ApiEndpoints.forgotPassword ||
        path == ApiEndpoints.resetPassword ||
        path == ApiEndpoints.logout;
  }

  /// One in-flight refresh is shared by all 401 responses.
  Future<String> refreshAccessToken() {
    final pending = _refreshing;
    if (pending != null) return pending;

    final future = _performRefresh();
    _refreshing = future;
    future.whenComplete(() {
      if (identical(_refreshing, future)) _refreshing = null;
    });
    return future;
  }

  Future<String> _performRefresh() async {
    final refreshToken = await _storage.refreshToken;
    if (refreshToken == null || refreshToken.isEmpty) {
      throw const UnauthorizedException();
    }
    try {
      final response = await _refreshDio.post<Map<String, dynamic>>(
        ApiEndpoints.refresh,
        data: {'refresh_token': refreshToken},
      );
      final pair = TokenPair.fromJson(asMap(response.data));
      if (pair.accessToken.isEmpty) throw const UnauthorizedException();
      await _storage.saveTokens(
        accessToken: pair.accessToken,
        refreshToken: pair.refreshToken.isEmpty
            ? refreshToken
            : pair.refreshToken,
      );
      return pair.accessToken;
    } on DioException catch (e) {
      throw mapDioException(e);
    }
  }

  Future<Map<String, String>> previewHeaders() async {
    final token = await _storage.accessToken;
    return {
      'Accept': 'image/*,application/pdf,*/*',
      if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
    };
  }

  Future<String?> currentAccessToken() => _storage.accessToken;
  Future<void> clearSession() => _storage.clearTokens();

  Future<Response<T>> get<T>(
    String path, {
    Map<String, dynamic>? queryParameters,
  }) => _run(() => _dio.get<T>(path, queryParameters: queryParameters));

  Future<Response<T>> post<T>(
    String path, {
    Object? data,
    Map<String, dynamic>? queryParameters,
    bool skipAuth = false,
  }) => _run(
    () => _dio.post<T>(
      path,
      data: data,
      queryParameters: queryParameters,
      options: skipAuth ? Options(extra: {'skipAuth': true}) : null,
    ),
  );

  Future<Response<T>> patch<T>(String path, {Object? data}) =>
      _run(() => _dio.patch<T>(path, data: data));

  Future<Response<T>> delete<T>(String path, {Object? data}) =>
      _run(() => _dio.delete<T>(path, data: data));

  Future<Response<dynamic>> upload(
    String path, {
    required FormData formData,
    ProgressCallback? onSendProgress,
  }) => _run(
    () => _dio.post<dynamic>(
      path,
      data: formData,
      onSendProgress: onSendProgress,
      options: Options(
        contentType: 'multipart/form-data',
        sendTimeout: const Duration(minutes: 5),
      ),
    ),
  );

  Future<void> download(
    String url,
    String savePath, {
    ProgressCallback? onReceiveProgress,
  }) => _run(
    () => _dio.download(
      url,
      savePath,
      onReceiveProgress: onReceiveProgress,
      options: Options(sendTimeout: const Duration(minutes: 2)),
    ),
  );

  Future<Response<T>> _run<T>(Future<Response<T>> Function() body) async {
    try {
      return await body();
    } on DioException catch (e) {
      final error = e.error;
      if (error is AppException) throw error;
      throw mapDioException(e);
    }
  }
}

/// Converts any Dio failure into a user-friendly app exception.
AppException mapDioException(DioException error) {
  switch (error.type) {
    case DioExceptionType.connectionTimeout:
    case DioExceptionType.sendTimeout:
    case DioExceptionType.receiveTimeout:
      return const TimeoutException();
    case DioExceptionType.connectionError:
      if (error.error is SocketException) return const NetworkException();
      return const NetworkException(
        'Could not connect to FamDrive. Please check your connection.',
      );
    case DioExceptionType.cancel:
      return const AppException('The request was cancelled.');
    case DioExceptionType.badCertificate:
      return const NetworkException('Could not verify the server certificate.');
    case DioExceptionType.badResponse:
    case DioExceptionType.unknown:
    default:
      final status = error.response?.statusCode;
      if (status != null) {
        return exceptionFromStatus(
          status,
          detailFromResponse(error.response?.data),
        );
      }
      if (error.error is AppException) return error.error as AppException;
      return const AppException('Something went wrong. Please try again.');
  }
}

/// Safely normalises Dio's differently-shaped response bodies.
Map<String, dynamic> asMap(Object? data) {
  if (data is Map<String, dynamic>) return data;
  if (data is Map) return Map<String, dynamic>.from(data);
  if (data is String && data.trim().isNotEmpty) {
    try {
      final decoded = jsonDecode(data);
      if (decoded is Map) return Map<String, dynamic>.from(decoded);
    } catch (_) {}
  }
  return <String, dynamic>{};
}

List<Map<String, dynamic>> asMapList(Object? data) {
  if (data is! List) return const [];
  return data
      .whereType<Map>()
      .map((e) => Map<String, dynamic>.from(e))
      .toList(growable: false);
}
