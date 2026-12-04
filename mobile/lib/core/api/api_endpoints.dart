/// All API paths defined in docs/API_CONTRACT.md (v1).
class ApiEndpoints {
  const ApiEndpoints._();

  static const String health = '/health';

  static const String authPrefix = '/api/auth';
  static const String register = '$authPrefix/register';
  static const String login = '$authPrefix/login';
  static const String refresh = '$authPrefix/refresh';
  static const String firebaseSession = '$authPrefix/firebase-session';
  static const String logout = '$authPrefix/logout';
  static const String forgotPassword = '$authPrefix/forgot-password';
  static const String resetPassword = '$authPrefix/reset-password';
  static const String me = '$authPrefix/me';

  static const String files = '/api/files';
  static const String filesUpload = '/api/files/upload';

  static const String folders = '/api/folders';

  static const String family = '/api/family';
  static const String familyInvitations = '/api/family/invitations';
  static const String familyInvitationsAccept = '/api/family/invitations/accept';
  static const String familyShared = '/api/family/shared';

  static const String storageUsage = '/api/storage/usage';
  static const String activity = '/api/activity';

  static String file(String id) => '/api/files/$id';
  static String fileDownload(String id) => '/api/files/$id/download';
  static String filePreview(String id) => '/api/files/$id/preview';
  static String fileMove(String id) => '/api/files/$id/move';
  static String folder(String id) => '/api/folders/$id';
  static String familyApprove(String userId) => '/api/family/members/$userId/approve';
  static String familyMember(String userId) => '/api/family/members/$userId';
}
