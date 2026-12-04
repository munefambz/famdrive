import '../../core/utils/formatters.dart';
import 'user_model.dart';

enum InvitationStatus { pending, accepted, expired }

extension InvitationStatusX on InvitationStatus {
  String get value => name;
  String get label => Formatters.titleCase(name);

  static InvitationStatus from(String? value) => InvitationStatus.values.firstWhere(
        (s) => s.name == value,
        orElse: () => InvitationStatus.pending,
      );
}

class Invitation {
  const Invitation({
    required this.id,
    required this.email,
    required this.code,
    required this.role,
    required this.status,
    required this.createdAt,
    required this.expiresAt,
  });

  final String id;
  final String email;
  final String code;
  final UserRole role;
  final InvitationStatus status;
  final DateTime? createdAt;
  final DateTime? expiresAt;

  bool get isPending => status == InvitationStatus.pending;

  factory Invitation.fromJson(Map<String, dynamic> json) => Invitation(
        id: json['id']?.toString() ?? '',
        email: json['email']?.toString() ?? '',
        code: json['code']?.toString() ?? '',
        role: UserRoleX.from(json['role']?.toString()),
        status: InvitationStatusX.from(json['status']?.toString()),
        createdAt: parseDate(json['created_at']),
        expiresAt: parseDate(json['expires_at']),
      );

  Map<String, dynamic> toJson() => {
        'id': id,
        'email': email,
        'code': code,
        'role': role.value,
        'status': status.value,
        'created_at': createdAt?.toUtc().toIso8601String(),
        'expires_at': expiresAt?.toUtc().toIso8601String(),
      };
}
