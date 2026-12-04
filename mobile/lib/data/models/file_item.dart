import 'package:flutter/material.dart';

import '../../core/utils/formatters.dart';

enum FileScope { private, shared }

enum FileKind { image, video, document, archive, other }

extension FileScopeX on FileScope {
  String get value => name;
  String get label => name == 'private' ? 'Private' : 'Shared';

  static FileScope from(String? value) =>
      value == 'shared' ? FileScope.shared : FileScope.private;
}

extension FileKindX on FileKind {
  String get value => name;
  String get label => Formatters.titleCase(name);

  static FileKind from(String? value) {
    return FileKind.values.firstWhere(
      (k) => k.name == value,
      orElse: () => FileKind.other,
    );
  }

  static FileKind fromMime(String mime) {
    if (mime.startsWith('image/')) return FileKind.image;
    if (mime.startsWith('video/')) return FileKind.video;
    if (mime.startsWith('audio/')) return FileKind.other;
    final lower = mime.toLowerCase();
    if (lower.contains('pdf') ||
        lower.contains('word') ||
        lower.contains('text') ||
        lower.contains('sheet') ||
        lower.contains('excel') ||
        lower.contains('presentation') ||
        lower.contains('powerpoint') ||
        lower.contains('document')) {
      return FileKind.document;
    }
    if (lower.contains('zip') ||
        lower.contains('rar') ||
        lower.contains('tar') ||
        lower.contains('gzip') ||
        lower.contains('compressed')) {
      return FileKind.archive;
    }
    return FileKind.other;
  }

  IconData get icon {
    switch (this) {
      case FileKind.image:
        return Icons.image_outlined;
      case FileKind.video:
        return Icons.video_file_outlined;
      case FileKind.document:
        return Icons.description_outlined;
      case FileKind.archive:
        return Icons.folder_zip_outlined;
      case FileKind.other:
        return Icons.insert_drive_file_outlined;
    }
  }
}

class FileItem {
  const FileItem({
    required this.id,
    required this.originalFilename,
    required this.mimeType,
    required this.sizeBytes,
    required this.ownerId,
    required this.scope,
    required this.createdAt,
    required this.updatedAt,
    required this.kind,
    this.folderId,
  });

  final String id;
  final String originalFilename;
  final String mimeType;
  final int sizeBytes;
  final String? folderId;
  final String ownerId;
  final FileScope scope;
  final DateTime? createdAt;
  final DateTime? updatedAt;
  final FileKind kind;

  bool get isImage => mimeType.startsWith('image/');
  bool get isPdf => mimeType == 'application/pdf' || originalFilename.toLowerCase().endsWith('.pdf');
  String get sizeLabel => Formatters.bytes(sizeBytes);
  String get extension => Formatters.fileExtension(originalFilename);

  factory FileItem.fromJson(Map<String, dynamic> json) {
    final mime = json['mime_type']?.toString() ?? 'application/octet-stream';
    return FileItem(
      id: json['id']?.toString() ?? '',
      originalFilename: json['original_filename']?.toString() ?? 'Untitled file',
      mimeType: mime,
      sizeBytes: _int(json['size_bytes']),
      folderId: json['folder_id']?.toString(),
      ownerId: json['owner_id']?.toString() ?? '',
      scope: FileScopeX.from(json['scope']?.toString()),
      createdAt: parseDate(json['created_at']),
      updatedAt: parseDate(json['updated_at']),
      kind: FileKindX.from(json['kind']?.toString()) == FileKind.other
          ? FileKindX.fromMime(mime)
          : FileKindX.from(json['kind']?.toString()),
    );
  }

  Map<String, dynamic> toJson() => {
        'id': id,
        'original_filename': originalFilename,
        'mime_type': mimeType,
        'size_bytes': sizeBytes,
        'folder_id': folderId,
        'owner_id': ownerId,
        'scope': scope.value,
        'created_at': createdAt?.toUtc().toIso8601String(),
        'updated_at': updatedAt?.toUtc().toIso8601String(),
        'kind': kind.value,
      };

  FileItem copyWith({
    String? id,
    String? originalFilename,
    String? mimeType,
    int? sizeBytes,
    String? folderId,
    bool clearFolder = false,
    String? ownerId,
    FileScope? scope,
    DateTime? createdAt,
    DateTime? updatedAt,
    FileKind? kind,
  }) {
    return FileItem(
      id: id ?? this.id,
      originalFilename: originalFilename ?? this.originalFilename,
      mimeType: mimeType ?? this.mimeType,
      sizeBytes: sizeBytes ?? this.sizeBytes,
      folderId: clearFolder ? null : folderId ?? this.folderId,
      ownerId: ownerId ?? this.ownerId,
      scope: scope ?? this.scope,
      createdAt: createdAt ?? this.createdAt,
      updatedAt: updatedAt ?? this.updatedAt,
      kind: kind ?? this.kind,
    );
  }

  static int _int(Object? value) {
    if (value is int) return value;
    if (value is num) return value.toInt();
    if (value is String) return int.tryParse(value) ?? 0;
    return 0;
  }

  @override
  String toString() => 'FileItem($id, $originalFilename)';
}
