/// Domain-level exceptions. UI never displays raw Dio/SocketException text.
class AppException implements Exception {
  const AppException(this.message, {this.statusCode});

  final String message;
  final int? statusCode;

  @override
  String toString() => message;
}

class NetworkException extends AppException {
  const NetworkException([
    String message = 'No internet connection. Please try again.',
  ]) : super(message);
}

class TimeoutException extends AppException {
  const TimeoutException([
    String message =
        'FamDrive is taking longer than usual to respond. Its server may be waking up; please wait a minute and try again.',
  ]) : super(message);
}

class UnauthorizedException extends AppException {
  const UnauthorizedException([
    String message = 'Your session has expired. Please sign in again.',
  ]) : super(message, statusCode: 401);
}

class ForbiddenException extends AppException {
  const ForbiddenException([
    String message = 'You do not have permission to do that.',
  ]) : super(message, statusCode: 403);
}

class NotFoundException extends AppException {
  const NotFoundException([
    String message = 'We could not find what you were looking for.',
  ]) : super(message, statusCode: 404);
}

class ValidationException extends AppException {
  const ValidationException(super.message, {super.statusCode = 422});
}

class ServerException extends AppException {
  const ServerException([
    String message = 'Something went wrong on our side. Please try again.',
  ]) : super(message, statusCode: 500);
}

class ConflictException extends AppException {
  const ConflictException([
    String message =
        'That change conflicts with something that already exists.',
  ]) : super(message, statusCode: 409);
}

class LocalStorageException extends AppException {
  const LocalStorageException([
    String message = 'Could not access secure storage on this device.',
  ]) : super(message);
}

/// Maps a non-2xx status to an exception and always uses the contract's
/// `{"detail": ...}` body when provided.
AppException exceptionFromStatus(int status, String? detail) {
  final message = (detail == null || detail.trim().isEmpty)
      ? null
      : detail.trim();
  switch (status) {
    case 400:
      return ValidationException(
        message ?? 'That request could not be completed.',
      );
    case 401:
      return UnauthorizedException(
        message ?? 'Your session has expired. Please sign in again.',
      );
    case 403:
      return ForbiddenException(
        message ?? 'You do not have permission to do that.',
      );
    case 404:
      return NotFoundException(
        message ?? 'We could not find what you were looking for.',
      );
    case 409:
      return ConflictException(
        message ?? 'That change conflicts with something that already exists.',
      );
    case 422:
      return ValidationException(
        message ?? 'Please check the information you entered.',
      );
    default:
      if (status >= 500) {
        return ServerException(
          message ?? 'Something went wrong on our side. Please try again.',
        );
      }
      return AppException(
        message ?? 'The request could not be completed.',
        statusCode: status,
      );
  }
}
