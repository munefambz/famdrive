/// Application-wide constants. No secrets or credentials live here.
class AppConstants {
  const AppConstants._();

  static const String appName = 'FamDrive';
  static const String tagline = "Your family's space.";

  /// Override with: --dart-define=API_BASE_URL=http://localhost:8000
  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'https://api.2030.co.zw',
  );

  static const String accessTokenKey = 'famdrive_access_token';
  static const String refreshTokenKey = 'famdrive_refresh_token';
  static const String onboardingKey = 'famdrive_onboarding_complete';

  static const int defaultPage = 1;
  static const int defaultPageSize = 25;
  static const int smallPageSize = 10;

  static const Duration connectTimeout = Duration(seconds: 15);
  static const Duration receiveTimeout = Duration(seconds: 90);
  static const Duration splashDelay = Duration(milliseconds: 1400);
}
