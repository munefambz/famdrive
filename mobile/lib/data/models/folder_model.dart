import '../../core/utils/formatters.dart';
import 'file_item.dart';

class Breadcrumb {
  const Breadcrumb({required this.id, required this.name});

  final String id;
  final String name;

  factory Breadcrumb.fromJson(Map<String, dynamic> json) => Breadcrumb(
        id: json['id']?.toString() ?? '',
        name: json['name']?.toString() ?? '',
      );

  Map<String, dynamic> toJson() => {'id': id, 'name': name};
}

class Folder {
  const Folder({
    required this.id,
    required this.name,
    required this.ownerId,
    required this.scope,
    required this.createdAt,
    required this.updatedAt,
    this.parentId,
    this.breadcrumbs = const [],
  });

  final String id;
  final String name;
  final String? parentId;
  final String ownerId;
  final FileScope scope;
  final DateTime? createdAt;
  final DateTime? updatedAt;
  final List<Breadcrumb> breadcrumbs;

  factory Folder.fromJson(Map<String, dynamic> json) {
    final crumbs = json['breadcrumbs'];
    return Folder(
      id: json['id']?.toString() ?? '',
      name: json['name']?.toString() ?? 'Untitled folder',
      parentId: json['parent_id']?.toString(),
      ownerId: json['owner_id']?.toString() ?? '',
      scope: FileScopeX.from(json['scope']?.toString()),
      createdAt: parseDate(json['created_at']),
      updatedAt: parseDate(json['updated_at']),
      breadcrumbs: crumbs is List
          ? crumbs
              .whereType<Map>()
              .map((e) => Breadcrumb.fromJson(Map<String, dynamic>.from(e)))
              .toList()
          : const [],
    );
  }

  Map<String, dynamic> toJson() => {
        'id': id,
        'name': name,
        'parent_id': parentId,
        'owner_id': ownerId,
        'scope': scope.value,
        'created_at': createdAt?.toUtc().toIso8601String(),
        'updated_at': updatedAt?.toUtc().toIso8601String(),
        'breadcrumbs': breadcrumbs.map((b) => b.toJson()).toList(),
      };

  Folder copyWith({
    String? id,
    String? name,
    String? parentId,
    bool clearParent = false,
    String? ownerId,
    FileScope? scope,
    DateTime? createdAt,
    DateTime? updatedAt,
    List<Breadcrumb>? breadcrumbs,
  }) {
    return Folder(
      id: id ?? this.id,
      name: name ?? this.name,
      parentId: clearParent ? null : parentId ?? this.parentId,
      ownerId: ownerId ?? this.ownerId,
      scope: scope ?? this.scope,
      createdAt: createdAt ?? this.createdAt,
      updatedAt: updatedAt ?? this.updatedAt,
      breadcrumbs: breadcrumbs ?? this.breadcrumbs,
    );
  }

  @override
  String toString() => 'Folder($id, $name)';
}
