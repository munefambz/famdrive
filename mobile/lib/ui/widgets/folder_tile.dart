import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_spacing.dart';
import '../../core/theme/app_text_styles.dart';
import '../../data/models/file_item.dart';
import '../../data/models/folder_model.dart';
import '../../providers/folders_provider.dart';

class FolderTile extends StatelessWidget {
  const FolderTile({
    super.key,
    required this.folder,
    required this.onTap,
    this.onRename,
    this.onDelete,
  });

  final Folder folder;
  final VoidCallback onTap;
  final VoidCallback? onRename;
  final VoidCallback? onDelete;

  @override
  Widget build(BuildContext context) {
    return ListTile(
      contentPadding: const EdgeInsets.symmetric(horizontal: AppSpacing.m, vertical: 6),
      leading: Container(
        height: 44,
        width: 44,
        decoration: BoxDecoration(
          color: AppColors.secondary,
          borderRadius: BorderRadius.circular(12),
        ),
        child: const Icon(Icons.folder_outlined, color: AppColors.primary, size: 22),
      ),
      title: Text(folder.name, style: AppTextStyles.bodyMedium, maxLines: 1,
          overflow: TextOverflow.ellipsis),
      subtitle: Text('Folder · ${folder.scope.label}', style: AppTextStyles.caption),
      onTap: onTap,
      trailing: PopupMenuButton<String>(
        tooltip: 'Folder actions',
        icon: const Icon(Icons.more_horiz, color: AppColors.secondaryText),
        onSelected: (value) {
          if (value == 'rename') onRename?.call();
          if (value == 'delete') onDelete?.call();
        },
        itemBuilder: (context) => const [
          PopupMenuItem(value: 'rename', child: Text('Rename')),
          PopupMenuItem(value: 'delete', child: Text('Delete')),
        ],
      ),
    );
  }
}

/// Lets the user choose a destination folder (or the root) before a move.
class FolderPickerDialog extends ConsumerStatefulWidget {
  const FolderPickerDialog({
    super.key,
    required this.scope,
    this.initialFolderId,
  });

  final FileScope scope;
  final String? initialFolderId;

  static Future<String?> show(
    BuildContext context, {
    required FileScope scope,
    String? initialFolderId,
  }) {
    return showDialog<String>(
      context: context,
      builder: (context) => FolderPickerDialog(
        scope: scope,
        initialFolderId: initialFolderId,
      ),
    );
  }

  @override
  ConsumerState<FolderPickerDialog> createState() => _FolderPickerDialogState();
}

class _FolderPickerDialogState extends ConsumerState<FolderPickerDialog> {
  final List<String?> _stack = [null];
  String? _selected;

  String? get _parentId => _stack.last;

  @override
  void initState() {
    super.initState();
    _selected = widget.initialFolderId;
  }

  @override
  Widget build(BuildContext context) {
    final query = FolderQuery(scope: widget.scope, parentId: _parentId);
    final state = ref.watch(foldersProvider(query));
    final canGoUp = _stack.length > 1;

    return AlertDialog(
      title: const Text('Move to folder'),
      content: SizedBox(
        width: double.maxFinite,
        height: 380,
        child: Column(
          children: [
            if (canGoUp)
              ListTile(
                leading: const Icon(Icons.arrow_upward, color: AppColors.primary),
                title: Text('Parent folder', style: AppTextStyles.bodyMedium),
                onTap: () => setState(() => _parentId =
                    ref.read(foldersProvider(FolderQuery(scope: widget.scope, parentId: _parentId)))
                        .folders
                        .isEmpty
                        ? null
                        : _parentId),
              ),
            ListTile(
              leading: Radio<String?>(
                value: null,
                groupValue: _selected,
                onChanged: (value) => setState(() => _selected = null),
              ),
              title: Text('Root (${widget.scope.label})', style: AppTextStyles.bodyMedium),
              onTap: () => setState(() => _selected = null),
            ),
            const Divider(),
            Expanded(
              child: state.loading
                  ? const Center(child: CircularProgressIndicator(strokeWidth: 2.2))
                  : state.error != null
                      ? Center(child: Text(state.error!, style: AppTextStyles.caption))
                      : state.folders.isEmpty
                          ? Center(
                              child: Text('No folders here yet.',
                                  style: AppTextStyles.caption))
                          : ListView.builder(
                              itemCount: state.folders.length,
                              itemBuilder: (context, index) {
                                final folder = state.folders[index];
                                final isSelected = _selected == folder.id;
                                return ListTile(
                                  leading: Radio<String?>(
                                    value: folder.id,
                                    groupValue: _selected,
                                    onChanged: (_) =>
                                        setState(() => _selected = folder.id),
                                  ),
                                  title: Text(folder.name,
                                      style: AppTextStyles.bodyMedium),
                                  onTap: () =>
                                      setState(() => _selected = folder.id),
                                  trailing: IconButton(
                                    tooltip: 'Open folder',
                                    icon: const Icon(Icons.chevron_right),
                                    onPressed: () => setState(() {
                                      _parentId = folder.id;
                                      _selected = folder.id;
                                    }),
                                  ),
                                );
                              },
                            ),
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: () => Navigator.of(context).pop(_selected),
          child: const Text('Move here'),
        ),
      ],
    );
  }
}
