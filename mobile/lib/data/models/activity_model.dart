import '../../core/utils/formatters.dart';

class Activity {
  const Activity({
    required this.id,
    required this.action,
    required this.targetType,
    required this.targetName,
    required this.createdAt,
  });

  final String id;
  final String action;
  final String targetType;
  final String targetName;
  final DateTime? createdAt;

  String get description {
    final verb = Formatters.titleCase(action.replaceAll('_', ' '));
    return '$verb ${targetName.isEmpty ? targetType : targetName}';
  }

  factory Activity.fromJson(Map<String, dynamic> json) => Activity(
        id: json['id']?.toString() ?? '',
        action: json['action']?.toString() ?? '',
        targetType: json['target_type']?.toString() ?? '',
        targetName: json['target_name']?.toString() ?? '',
        createdAt: parseDate(json['created_at']),
      );

  Map<String, dynamic> toJson() => {
        'id': id,
        'action': action,
        'target_type': targetType,
        'target_name': targetName,
        'created_at': createdAt?.toUtc().toIso8601String(),
      };
}
