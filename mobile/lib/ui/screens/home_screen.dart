import 'package:cached_network_image/cached_network_image.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_spacing.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/formatters.dart';
import '../../data/models/file_item.dart';
import '../../data/repositories/files_repository.dart';
import '../../data/models/storage_usage_model.dart';
import '../../providers/auth_provider.dart';
import '../../providers/core_providers.dart';
import '../../providers/files_provider.dart';
import '../../providers/storage_provider.dart';
import '../../providers/upload_provider.dart';
import '../widgets/app_button.dart';
import '../widgets/states.dart';

const _photosQuery = FileQuery(
  scope: FileScope.private,
  kind: 'image',
  pageSize: 60,
);

const _allFilesQuery = FileQuery(scope: FileScope.private, pageSize: 60);

const _sharedFilesQuery = FileQuery(scope: FileScope.shared, pageSize: 60);

class HomeScreen extends ConsumerStatefulWidget {
  const HomeScreen({super.key});

  @override
  ConsumerState<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends ConsumerState<HomeScreen> {
  int _selectedIndex = 0;

  static const _titles = ['Home', 'Photos', 'Files', 'Shared'];

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(storageUsageProvider.notifier).load();
      ref.read(filesProvider(recentFilesQuery).notifier).load();
    });
  }

  Future<void> _uploadFiles() async {
    final source = await showModalBottomSheet<FileType>(
      context: context,
      showDragHandle: true,
      builder: (sheetContext) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(
            AppSpacing.l,
            0,
            AppSpacing.l,
            AppSpacing.l,
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                'Upload to FamDrive',
                style: Theme.of(sheetContext).textTheme.titleMedium,
              ),
              const SizedBox(height: AppSpacing.s),
              ListTile(
                leading: const Icon(Icons.photo_library_outlined),
                title: const Text('Photos & Videos'),
                subtitle: const Text('Choose from your Photos library'),
                onTap: () => Navigator.of(sheetContext).pop(FileType.media),
              ),
              ListTile(
                leading: const Icon(Icons.folder_open_rounded),
                title: const Text('Files & Documents'),
                subtitle: const Text('Browse folders and documents'),
                onTap: () => Navigator.of(sheetContext).pop(FileType.any),
              ),
            ],
          ),
        ),
      ),
    );
    if (source == null || !mounted) return;

    List<PlatformFile> result;
    try {
      result = await FilePicker.pickFiles(type: source);
    } on PlatformException {
      if (mounted) {
        _showMessage('Could not open the file picker. Please try again.');
      }
      return;
    }

    if (result.isEmpty || !mounted) return;
    final picks = <UploadPick>[];
    var unreadableFiles = 0;
    for (final file in result) {
      try {
        final size = await file.length();
        if (size == null) {
          unreadableFiles++;
          continue;
        }
        final path = file.path;
        picks.add(
          UploadPick(
            path: path,
            openRead: path == null ? () => file.xFile.openRead() : null,
            name: file.name,
            size: size,
          ),
        );
      } on PlatformException {
        unreadableFiles++;
      }
    }

    if (!mounted) return;

    if (picks.isEmpty) {
      _showMessage('These files could not be opened from this device.');
      return;
    }

    final scope = _selectedIndex == 3 ? FileScope.shared : FileScope.private;
    final uploader = ref.read(uploadProvider.notifier);
    final previousIds = ref
        .read(uploadProvider)
        .tasks
        .map((task) => task.id)
        .toSet();
    uploader.enqueue(picks, scope: scope);
    final queuedIds = ref
        .read(uploadProvider)
        .tasks
        .where(
          (task) =>
              task.status == UploadStatus.queued &&
              !previousIds.contains(task.id),
        )
        .map((task) => task.id)
        .toSet();

    _showMessage(
      'Uploading ${picks.length} ${picks.length == 1 ? 'file' : 'files'}…',
    );
    await uploader.start();
    if (!mounted) return;

    await Future.wait([
      ref.read(storageUsageProvider.notifier).refresh(),
      ref.read(filesProvider(recentFilesQuery).notifier).refresh(),
      if (scope == FileScope.shared)
        ref.read(filesProvider(_sharedFilesQuery).notifier).refresh(),
      if (scope == FileScope.private)
        ref.read(filesProvider(_allFilesQuery).notifier).refresh(),
      if (scope == FileScope.private)
        ref.read(filesProvider(_photosQuery).notifier).refresh(),
    ]);

    final batchTasks = ref
        .read(uploadProvider)
        .tasks
        .where((task) => queuedIds.contains(task.id))
        .toList();
    final failed = batchTasks
        .where((task) => task.status == UploadStatus.failed)
        .firstOrNull;
    final doneCount = batchTasks
        .where((task) => task.status == UploadStatus.done)
        .length;
    if (failed != null) {
      _showMessage(failed.error ?? 'Upload failed. Please try again.');
      return;
    }
    if (doneCount == 0) {
      _showMessage('Upload did not complete. Please try again.');
      return;
    }
    _showMessage(
      'Uploaded $doneCount ${doneCount == 1 ? 'file' : 'files'}'
      '${unreadableFiles == 0 ? '.' : ' · $unreadableFiles could not be read.'}',
    );
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _showAccount() async {
    final user = ref.read(currentUserProvider);
    await showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      builder: (context) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(
            AppSpacing.l,
            AppSpacing.s,
            AppSpacing.l,
            AppSpacing.l,
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  CircleAvatar(
                    backgroundColor: AppColors.secondary,
                    foregroundColor: AppColors.primary,
                    child: Text(user?.initials ?? 'F'),
                  ),
                  const SizedBox(width: AppSpacing.m),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          user?.fullName ?? 'FamDrive account',
                          style: AppTextStyles.bodyMedium,
                        ),
                        Text(
                          user?.email ?? '',
                          style: AppTextStyles.caption,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: AppSpacing.l),
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.logout_rounded),
                title: const Text('Sign out'),
                onTap: () async {
                  Navigator.of(context).pop();
                  await ref.read(authProvider.notifier).logout();
                },
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            const Icon(Icons.cloud_done_rounded, color: AppColors.primary),
            const SizedBox(width: AppSpacing.s),
            Text(
              _selectedIndex == 0 ? 'FamDrive' : _titles[_selectedIndex],
              style: AppTextStyles.title,
            ),
          ],
        ),
        actions: [
          IconButton(
            tooltip: 'Account',
            onPressed: _showAccount,
            icon: CircleAvatar(
              radius: 16,
              backgroundColor: AppColors.secondary,
              foregroundColor: AppColors.primary,
              child: Text(
                ref.watch(currentUserProvider)?.initials ?? 'F',
                style: AppTextStyles.caption.copyWith(
                  color: AppColors.primary,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
          ),
          const SizedBox(width: AppSpacing.s),
        ],
      ),
      body: SafeArea(
        top: false,
        child: switch (_selectedIndex) {
          0 => _HomeDashboard(
            onUpload: _uploadFiles,
            onNavigate: (index) => setState(() => _selectedIndex = index),
          ),
          1 => _FilesBrowser(
            key: const ValueKey('photos'),
            query: _photosQuery,
            title: 'Your photos',
            subtitle: 'Every moment, all together.',
            grid: true,
            onUpload: _uploadFiles,
          ),
          2 => _FilesBrowser(
            key: const ValueKey('files'),
            query: _allFilesQuery,
            title: 'Your files',
            subtitle: 'Documents and memories in one safe place.',
            onUpload: _uploadFiles,
          ),
          _ => _FilesBrowser(
            key: const ValueKey('shared'),
            query: _sharedFilesQuery,
            title: 'Family shared',
            subtitle: 'Files shared with your family.',
            onUpload: _uploadFiles,
          ),
        },
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _uploadFiles,
        icon: const Icon(Icons.add_rounded),
        label: const Text('Upload'),
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _selectedIndex,
        onDestinationSelected: (index) =>
            setState(() => _selectedIndex = index),
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.home_outlined),
            selectedIcon: Icon(Icons.home_rounded),
            label: 'Home',
          ),
          NavigationDestination(
            icon: Icon(Icons.photo_outlined),
            selectedIcon: Icon(Icons.photo_rounded),
            label: 'Photos',
          ),
          NavigationDestination(
            icon: Icon(Icons.folder_outlined),
            selectedIcon: Icon(Icons.folder_rounded),
            label: 'Files',
          ),
          NavigationDestination(
            icon: Icon(Icons.people_outline_rounded),
            selectedIcon: Icon(Icons.people_rounded),
            label: 'Shared',
          ),
        ],
      ),
    );
  }
}

class _HomeDashboard extends ConsumerWidget {
  const _HomeDashboard({required this.onUpload, required this.onNavigate});

  final VoidCallback onUpload;
  final ValueChanged<int> onNavigate;

  Future<void> _refresh(WidgetRef ref) async {
    await Future.wait([
      ref.read(storageUsageProvider.notifier).refresh(),
      ref.read(filesProvider(recentFilesQuery).notifier).refresh(),
    ]);
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final user = ref.watch(currentUserProvider);
    final usage = ref.watch(storageUsageProvider);
    final recent = ref.watch(filesProvider(recentFilesQuery));
    final firstName = user?.fullName.trim().split(RegExp(r'\s+')).first;

    return RefreshIndicator(
      onRefresh: () => _refresh(ref),
      child: CustomScrollView(
        physics: const AlwaysScrollableScrollPhysics(),
        slivers: [
          SliverPadding(
            padding: const EdgeInsets.fromLTRB(
              AppSpacing.l,
              AppSpacing.m,
              AppSpacing.l,
              AppSpacing.xl,
            ),
            sliver: SliverList(
              delegate: SliverChildListDelegate([
                Text(
                  'Your family, all together.',
                  style: AppTextStyles.caption.copyWith(
                    color: AppColors.primary,
                    fontWeight: FontWeight.w700,
                    letterSpacing: 0.3,
                  ),
                ),
                const SizedBox(height: AppSpacing.s),
                Text(
                  firstName == null || firstName.isEmpty
                      ? 'A home for what matters.'
                      : 'Good to see you, $firstName.',
                  style: AppTextStyles.heading,
                ),
                const SizedBox(height: AppSpacing.l),
                _StorageCard(usage: usage),
                const SizedBox(height: AppSpacing.l),
                Row(
                  children: [
                    Expanded(
                      child: _QuickAction(
                        icon: Icons.photo_library_outlined,
                        label: 'Photos',
                        onTap: () => onNavigate(1),
                      ),
                    ),
                    const SizedBox(width: AppSpacing.s),
                    Expanded(
                      child: _QuickAction(
                        icon: Icons.upload_file_rounded,
                        label: 'Upload',
                        onTap: onUpload,
                      ),
                    ),
                    const SizedBox(width: AppSpacing.s),
                    Expanded(
                      child: _QuickAction(
                        icon: Icons.people_outline_rounded,
                        label: 'Family',
                        onTap: () => onNavigate(3),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: AppSpacing.xl),
                SectionHeader(
                  title: 'Recently added',
                  action: 'See all',
                  onAction: () => onNavigate(2),
                ),
                const SizedBox(height: AppSpacing.s),
                if (recent.loading && recent.files.isEmpty)
                  const Padding(
                    padding: EdgeInsets.symmetric(vertical: AppSpacing.xl),
                    child: Center(child: CircularProgressIndicator()),
                  )
                else if (recent.error != null && recent.files.isEmpty)
                  _InlineError(
                    message: recent.error!,
                    onRetry: () => ref
                        .read(filesProvider(recentFilesQuery).notifier)
                        .refresh(),
                  )
                else if (recent.files.isEmpty)
                  const EmptyState(
                    icon: Icons.cloud_upload_outlined,
                    title: 'Start your family library',
                    message: 'Upload a photo, video or document and keep it safe in one place.',
                  )
                else
                  ...recent.files
                      .take(6)
                      .map(
                        (file) => _RecentFileRow(
                          file: file,
                          onTap: () => _showFileDetails(context, file),
                        ),
                      ),
              ]),
            ),
          ),
        ],
      ),
    );
  }
}

class _StorageCard extends StatelessWidget {
  const _StorageCard({required this.usage});

  final AsyncValue<StorageUsage> usage;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(AppSpacing.l),
      decoration: BoxDecoration(
        color: AppColors.primary,
        borderRadius: BorderRadius.circular(AppSpacing.largeCardRadius),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Expanded(
                child: Text(
                  'Your family cloud',
                  style: TextStyle(
                    color: Colors.white,
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              Icon(
                Icons.cloud_done_outlined,
                color: Colors.white.withValues(alpha: 0.8),
                size: 22,
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.l),
          usage.when(
            loading: () => const LinearProgressIndicator(
              backgroundColor: Color(0x668BA894),
              color: Colors.white,
            ),
            error: (_, __) => const Text(
              'Could not load storage usage.',
              style: TextStyle(color: Colors.white),
            ),
            data: (value) => Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  value.limitBytes > 0
                      ? Formatters.bytes(value.usedBytes)
                      : 'Storage',
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 30,
                    height: 1.1,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: AppSpacing.s),
                Text(
                  value.limitBytes > 0
                      ? '${Formatters.bytes(value.freeBytes)} available'
                      : 'Your family files, in one safe place',
                  style: TextStyle(
                    color: Colors.white.withValues(alpha: 0.78),
                    fontSize: 13,
                  ),
                ),
                const SizedBox(height: AppSpacing.m),
                ClipRRect(
                  borderRadius: BorderRadius.circular(20),
                  child: LinearProgressIndicator(
                    value: value.progress,
                    minHeight: 8,
                    backgroundColor: Colors.white.withValues(alpha: 0.24),
                    color: Colors.white,
                  ),
                ),
                if (value.limitBytes > 0) ...[
                  const SizedBox(height: AppSpacing.s),
                  Align(
                    alignment: Alignment.centerRight,
                    child: Text(
                      '${Formatters.bytes(value.limitBytes)} total',
                      style: TextStyle(
                        color: Colors.white.withValues(alpha: 0.78),
                        fontSize: 12,
                      ),
                    ),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _QuickAction extends StatelessWidget {
  const _QuickAction({
    required this.icon,
    required this.label,
    required this.onTap,
  });

  final IconData icon;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: AppColors.white,
      borderRadius: BorderRadius.circular(AppSpacing.cardRadius),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(AppSpacing.cardRadius),
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: AppSpacing.m),
          child: Column(
            children: [
              Icon(icon, color: AppColors.primary, size: 22),
              const SizedBox(height: AppSpacing.s),
              Text(label, style: AppTextStyles.caption),
            ],
          ),
        ),
      ),
    );
  }
}

class _FilesBrowser extends ConsumerStatefulWidget {
  const _FilesBrowser({
    super.key,
    required this.query,
    required this.title,
    required this.subtitle,
    required this.onUpload,
    this.grid = false,
  });

  final FileQuery query;
  final String title;
  final String subtitle;
  final VoidCallback onUpload;
  final bool grid;

  @override
  ConsumerState<_FilesBrowser> createState() => _FilesBrowserState();
}

class _FilesBrowserState extends ConsumerState<_FilesBrowser> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(filesProvider(widget.query).notifier).load();
    });
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(filesProvider(widget.query));

    return Padding(
      padding: const EdgeInsets.fromLTRB(
        AppSpacing.l,
        AppSpacing.m,
        AppSpacing.l,
        0,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(widget.title, style: AppTextStyles.heading),
          const SizedBox(height: AppSpacing.xs),
          Text(
            widget.subtitle,
            style: AppTextStyles.body.copyWith(color: AppColors.secondaryText),
          ),
          const SizedBox(height: AppSpacing.l),
          Expanded(
            child: state.loading && state.files.isEmpty
                ? const Center(child: CircularProgressIndicator())
                : state.error != null && state.files.isEmpty
                ? ErrorState(
                    message: state.error!,
                    onRetry: () => ref
                        .read(filesProvider(widget.query).notifier)
                        .refresh(),
                  )
                : state.files.isEmpty
                ? EmptyState(
                    icon: widget.grid
                        ? Icons.photo_library_outlined
                        : Icons.folder_open_outlined,
                    title: widget.grid
                        ? 'Your photos will live here'
                        : 'Nothing here yet',
                    message: widget.grid
                        ? 'Upload your family photos to start building your gallery.'
                        : 'Upload a file and it will be ready whenever your family needs it.',
                    actionLabel: 'Upload files',
                    onAction: widget.onUpload,
                  )
                : RefreshIndicator(
                    onRefresh: () => ref
                        .read(filesProvider(widget.query).notifier)
                        .refresh(),
                    child: widget.grid
                        ? _PhotoGrid(
                            files: state.files,
                            onTap: (file) => _showFileDetails(context, file),
                          )
                        : _FileList(
                            files: state.files,
                            onTap: (file) => _showFileDetails(context, file),
                          ),
                  ),
          ),
        ],
      ),
    );
  }
}

class _FileList extends StatelessWidget {
  const _FileList({required this.files, required this.onTap});

  final List<FileItem> files;
  final ValueChanged<FileItem> onTap;

  @override
  Widget build(BuildContext context) {
    return ListView.separated(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.only(bottom: 100),
      itemCount: files.length,
      separatorBuilder: (_, __) => const SizedBox(height: AppSpacing.s),
      itemBuilder: (context, index) {
        final file = files[index];
        return Material(
          color: AppColors.white,
          borderRadius: BorderRadius.circular(AppSpacing.cardRadius),
          child: ListTile(
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(AppSpacing.cardRadius),
            ),
            leading: Container(
              width: 44,
              height: 44,
              decoration: BoxDecoration(
                color: _kindTint(file.kind),
                borderRadius: BorderRadius.circular(12),
              ),
              child: Icon(file.kind.icon, color: AppColors.primary),
            ),
            title: Text(
              file.originalFilename,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: AppTextStyles.bodyMedium,
            ),
            subtitle: Text(
              '${file.sizeLabel} · ${file.scope.label}',
              style: AppTextStyles.caption,
            ),
            trailing: const Icon(
              Icons.chevron_right_rounded,
              color: AppColors.secondaryText,
            ),
            onTap: () => onTap(file),
          ),
        );
      },
    );
  }
}

class _PhotoGrid extends StatelessWidget {
  const _PhotoGrid({required this.files, required this.onTap});

  final List<FileItem> files;
  final ValueChanged<FileItem> onTap;

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final columns = constraints.maxWidth >= 600 ? 5 : 3;
        return GridView.builder(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.only(bottom: 100),
          gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
            crossAxisCount: columns,
            crossAxisSpacing: AppSpacing.s,
            mainAxisSpacing: AppSpacing.s,
          ),
          itemCount: files.length,
          itemBuilder: (context, index) {
            final file = files[index];
            return ClipRRect(
              borderRadius: BorderRadius.circular(AppSpacing.smallCardRadius),
              child: Material(
                color: AppColors.secondary,
                child: InkWell(
                  onTap: () => onTap(file),
                  child: _PhotoPreview(file: file),
                ),
              ),
            );
          },
        );
      },
    );
  }
}

class _PhotoPreview extends ConsumerWidget {
  const _PhotoPreview({required this.file});

  final FileItem file;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final headers = ref.watch(previewHeadersProvider).asData?.value;
    if (headers == null) {
      return const Center(
        child: Icon(Icons.image_outlined, color: AppColors.primary, size: 30),
      );
    }

    final baseUrl = ref.watch(apiClientProvider).baseUrl;
    final path = ref.watch(filesRepositoryProvider).previewUrl(file.id);
    final url = Uri.parse(baseUrl).resolve(path).toString();

    return CachedNetworkImage(
      imageUrl: url,
      httpHeaders: headers,
      fit: BoxFit.cover,
      placeholder: (_, __) => const Center(
        child: Icon(Icons.image_outlined, color: AppColors.primary, size: 30),
      ),
      errorWidget: (_, __, ___) => const Center(
        child: Icon(
          Icons.broken_image_outlined,
          color: AppColors.secondaryText,
          size: 28,
        ),
      ),
    );
  }
}

class _RecentFileRow extends StatelessWidget {
  const _RecentFileRow({required this.file, required this.onTap});

  final FileItem file;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.s),
      child: Material(
        color: AppColors.white,
        borderRadius: BorderRadius.circular(AppSpacing.cardRadius),
        child: ListTile(
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AppSpacing.cardRadius),
          ),
          leading: Icon(file.kind.icon, color: AppColors.primary),
          title: Text(
            file.originalFilename,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: AppTextStyles.bodyMedium,
          ),
          subtitle: Text(file.sizeLabel, style: AppTextStyles.caption),
          onTap: onTap,
        ),
      ),
    );
  }
}

class _InlineError extends StatelessWidget {
  const _InlineError({required this.message, required this.onRetry});

  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.m),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            message,
            style: AppTextStyles.body.copyWith(color: AppColors.error),
          ),
          TextButton(onPressed: onRetry, child: const Text('Try again')),
        ],
      ),
    );
  }
}

Color _kindTint(FileKind kind) {
  return switch (kind) {
    FileKind.image => AppColors.imageTint,
    FileKind.video => AppColors.videoTint,
    FileKind.document => AppColors.documentTint,
    FileKind.archive => AppColors.archiveTint,
    FileKind.other => AppColors.otherTint,
  };
}

void _showFileDetails(BuildContext context, FileItem file) {
  showModalBottomSheet<void>(
    context: context,
    showDragHandle: true,
    builder: (context) => SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(
          AppSpacing.l,
          AppSpacing.s,
          AppSpacing.l,
          AppSpacing.xl,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              file.originalFilename,
              style: AppTextStyles.title,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
            const SizedBox(height: AppSpacing.m),
            Text(
              '${file.kind.label} · ${file.sizeLabel}',
              style: AppTextStyles.body,
            ),
            const SizedBox(height: AppSpacing.xs),
            Text('${file.scope.label} storage', style: AppTextStyles.caption),
          ],
        ),
      ),
    ),
  );
}
