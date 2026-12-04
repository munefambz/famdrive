import '../../core/utils/formatters.dart';

enum UserRole { admin, member }

enum UserStatus { pending, active, suspended }

extension UserRoleX on UserRole {
  String get value => name;
  String get label => name == 'admin' ? 'Admin' : 'Member';

  static UserRole from(String? value) {
    return UserRole.values.firstWhere(
      (r) => r.name == value,
      orElse: () => UserRole.member,
    );
  }
}

extension UserStatusX on UserStatus {
  String get value => name;
  String get label {
    switch (this) {
      case UserStatus.active:
        return 'Active';
      case UserStatus.pending:
        return 'Pending approval';
      case UserStatus.suspended:
        return 'Suspended';
    }
  }

  static UserStatus from(String? value) {
    return UserStatus.values.firstWhere(
      (s) => s.name == value,
      orElse: () => UserStatus.pending,
    );
  }
}

class User {
  const User({
    required this.id,
    required this.fullName,
    required this.email,
    required this.role,
    required this.status,
    required this.createdAt,
    required this.storageUsedBytes,
    required this.storageLimitBytes,
    this.avatarUrl,
  });

  final String id;
  final String fullName;
  final String email;
  final UserRole role;
  final UserStatus status;
  final String? avatarUrl;
  final DateTime? createdAt;
  final int storageUsedBytes;
  final int storageLimitBytes;

  String get initials => Formatters.initials(fullName);
  bool get isAdmin => role == UserRole.admin;
  bool get isActive => status == UserStatus.active;

  factory User.fromJson(Map<String, dynamic> json) {
    return User(
      id: json['id']?.toString() ?? '',
      fullName: json['full_name']?.toString() ?? '',
      email: json['email']?.toString() ?? '',
      role: UserRoleX.from(json['role']?.toString()),
      status: UserStatusX.from(json['status']?.toString()),
      avatarUrl: json['avatar_url']?.toString(),
      createdAt: parseDate(json['created_at']),
      storageUsedBytes: _int(json['storage_used_bytes']),
      storageLimitBytes: _int(json['storage_limit_bytes']),
    );
  }

  Map<String, dynamic> toJson() => {
        'id': id,
        'full_name': fullName,
        'email': email,
        'role': role.value,
        'status': status.value,
        'avatar_url': avatarUrl,
        'created_at': createdAt?.toUtc().toIso8601String(),
        'storage_used_bytes': storageUsedBytes,
        'storage_limit_bytes': storageLimitBytes,
      };

  User copyWith({
    String? id,
    String? fullName,
    String? email,
    UserRole? role,
    UserStatus? status,
    String? avatarUrl,
    DateTime? createdAt,
    int? storageUsedBytes,
    int? storageLimitBytes,
  }) {
    return User(
      id: id ?? this.id,
      fullName: fullName ?? this.fullName,
      email: email ?? this.email,
      role: role ?? this.role,
      status: status ?? this.status,
      avatarUrl: avatarUrl ?? this.avatarUrl,
      createdAt: createdAt ?? this.createdAt,
      storageUsedBytes: storageUsedBytes ?? this.storageUsedBytes,
      storageLimitBytes: storageLimitBytes ?? this.storageLimitBytes,
    );
  }

  static int _int(Object? value) {
    if (value is int) return value;
    if (value is num) return value.toInt();
    if (value is String) return int.tryParse(value) ?? 0;
    return 0;
  }

  @override
  String toString() => 'User($id, $email, ${status.value})';
}
