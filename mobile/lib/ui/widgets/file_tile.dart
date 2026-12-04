import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_spacing.dart';
import '../../core/theme/app_text_styles.dart';
import '../../data/models/file_item.dart';

class FileTile extends StatelessWidget {
  const FileTile({
    super.key,
    required this.file,
    required this.onTap,
    this.onRename,
    this.onMove,
    this.onDelete,
    this.onDownload,
  });

  final FileItem file;
  final VoidCallback onTap;
  final VoidCallback? onRename;
  final VoidCallback? onMove;
  final VoidCallback? onDelete;
  final VoidCallback? onDownload;

  @override
  Widget build(BuildContext context) {
    return ListTile(
      contentPadding: const EdgeInsets.symmetric(horizontal: AppSpacing.m, vertical: 6),
      leading: Container(
        height: 44,
        width: 44,
        decoration: BoxDecoration(
          color: _tint(file.kind),
          borderRadius: BorderRadius.circular(12),
        ),
        child: Icon(file.kind.icon, color: AppColors.primary, size: 21),
      ),
      title: Text(
        file.originalFilename,
        style: AppTextStyles.bodyMedium,
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
      ),
      subtitle: Text(
        '${file.sizeLabel}  ·  ${file.scope.label}',
        style: AppTextStyles.caption,
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
      ),
      onTap: onTap,
      trailing: PopupMenuButton<String>(
        tooltip: 'File actions',
        icon: const Icon(Icons.more_horiz, color: AppColors.secondaryText),
        onSelected: (value) {
          switch (value) {
            case 'rename':
              onRename?.call();
            case 'move':
              onMove?.call();
            case 'download':
              onDownload?.call();
            case 'delete':
              onDelete?.call();
          }
        },
        itemBuilder: (context) => const [
          PopupMenuItem(value: 'rename', child: Text('Rename')),
          PopupMenuItem(value: 'move', child: Text('Move to folder')),
          PopupMenuItem(value: 'download', child: Text('Download')),
          PopupMenuDivider(),
          PopupMenuItem(value: 'delete', child: Text('Delete')),
        ],
      ),
    );
  }

  static Color _tint(FileKind kind) {
    switch (kind) {
      case FileKind.image:
        return AppColors.imageTint;
      case FileKind.video:
        return AppColors.videoTint;
      case FileKind.document:
        return AppColors.documentTint;
      case FileKind.archive:
        return AppColors.archiveTint;
      case FileKind.other:
        return AppColors.otherTint;
    }
  }
}

class FileGridCard extends StatelessWidget {
  const FileGridCard({
    super.key,
    required this.file,
    required this.onTap,
  });

  final FileItem file;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: AppColors.white,
      borderRadius: BorderRadius.circular(AppSpacing.smallCardRadius),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(AppSpacing.smallCardRadius),
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.s),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Center(
                  child: Icon(
                    file.kind.icon,
                    size: 34,
                    color: AppColors.primary,
                  ),
                ),
              ),
              const SizedBox(height: AppSpacing.s),
              Text(
                file.originalFilename,
                style: AppTextStyles.bodyMedium,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
              const SizedBox(height: 2),
              Text(file.sizeLabel, style: AppTextStyles.caption),
            ],
          ),
        ),
      ),
    );
  }
}
