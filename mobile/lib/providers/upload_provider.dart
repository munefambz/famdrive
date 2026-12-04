import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/errors/exceptions.dart';
import '../data/models/file_item.dart';
import '../data/repositories/files_repository.dart';
import 'core_providers.dart';

enum UploadStatus { queued, uploading, done, failed }

class UploadPick {
  const UploadPick({
    this.path,
    this.openRead,
    required this.name,
    required this.size,
  }) : assert(path != null || openRead != null);

  final String? path;
  final Stream<List<int>> Function()? openRead;
  final String name;
  final int size;
}

class UploadTask {
  const UploadTask({
    required this.id,
    required this.name,
    this.path,
    this.openRead,
    required this.size,
    required this.scope,
    this.folderId,
    this.status = UploadStatus.queued,
    this.progress = 0,
    this.error,
    this.uploaded,
  }) : assert(path != null || openRead != null);

  final String id;
  final String name;
  final String? path;
  final Stream<List<int>> Function()? openRead;
  final int size;
  final FileScope scope;
  final String? folderId;
  final UploadStatus status;
  final double progress;
  final String? error;
  final FileItem? uploaded;

  bool get isActive =>
      status == UploadStatus.queued || status == UploadStatus.uploading;

  UploadTask copyWith({
    UploadStatus? status,
    double? progress,
    String? error,
    bool clearError = false,
    FileItem? uploaded,
  }) {
    return UploadTask(
      id: id,
      name: name,
      path: path,
      openRead: openRead,
      size: size,
      scope: scope,
      folderId: folderId,
      status: status ?? this.status,
      progress: progress ?? this.progress,
      error: clearError ? null : error ?? this.error,
      uploaded: uploaded ?? this.uploaded,
    );
  }
}

class UploadQueueState {
  const UploadQueueState({this.tasks = const [], this.running = false});

  final List<UploadTask> tasks;
  final bool running;

  int get activeCount => tasks.where((t) => t.isActive).length;
  int get doneCount => tasks.where((t) => t.status == UploadStatus.done).length;
  int get failedCount =>
      tasks.where((t) => t.status == UploadStatus.failed).length;

  UploadQueueState copyWith({List<UploadTask>? tasks, bool? running}) {
    return UploadQueueState(
      tasks: tasks ?? this.tasks,
      running: running ?? this.running,
    );
  }
}

class UploadNotifier extends StateNotifier<UploadQueueState> {
  UploadNotifier(this._repository) : super(const UploadQueueState());

  final FilesRepository _repository;
  bool _started = false;

  void enqueue(
    List<UploadPick> picks, {
    required FileScope scope,
    String? folderId,
  }) {
    final now = DateTime.now().microsecondsSinceEpoch;
    final additions = picks.asMap().entries.map(
      (entry) => UploadTask(
        id: '$now-${entry.key}',
        name: entry.value.name,
        path: entry.value.path,
        openRead: entry.value.openRead,
        size: entry.value.size,
        scope: scope,
        folderId: folderId,
      ),
    );
    state = state.copyWith(tasks: [...state.tasks, ...additions]);
  }

  Future<void> start() async {
    if (state.running ||
        !state.tasks.any((t) => t.status == UploadStatus.queued)) {
      return;
    }
    _started = true;
    state = state.copyWith(running: true);
    try {
      for (var i = 0; i < state.tasks.length; i++) {
        final task = state.tasks[i];
        if (task.status != UploadStatus.queued) continue;
        await _process(task);
      }
    } finally {
      if (mounted) state = state.copyWith(running: false);
    }
  }

  Future<void> retry(String id) async {
    _update(
      id,
      (t) => t.copyWith(
        status: UploadStatus.queued,
        progress: 0,
        clearError: true,
      ),
    );
    await start();
  }

  void remove(String id) {
    state = state.copyWith(
      tasks: state.tasks.where((t) => t.id != id).toList(),
    );
  }

  void clearCompleted() {
    state = state.copyWith(
      tasks: state.tasks
          .where(
            (t) =>
                t.status != UploadStatus.done &&
                t.status != UploadStatus.failed,
          )
          .toList(),
    );
  }

  void reset() {
    _started = false;
    state = const UploadQueueState();
  }

  bool get hasStarted => _started;

  Future<void> _process(UploadTask task) async {
    _update(
      task.id,
      (t) => t.copyWith(
        status: UploadStatus.uploading,
        progress: 0.01,
        clearError: true,
      ),
    );
    try {
      final file = await _repository.uploadSingle(
        filename: task.name,
        path: task.path,
        openRead: task.openRead,
        size: task.size,
        scope: task.scope,
        folderId: task.folderId,
        onSendProgress: (sent, total) {
          if (total <= 0) return;
          _update(
            task.id,
            (t) => t.copyWith(progress: (sent / total).clamp(0.0, 1.0)),
          );
        },
      );
      _update(
        task.id,
        (t) =>
            t.copyWith(status: UploadStatus.done, progress: 1, uploaded: file),
      );
    } on AppException catch (e) {
      _update(
        task.id,
        (t) => t.copyWith(status: UploadStatus.failed, error: e.message),
      );
    } catch (_) {
      _update(
        task.id,
        (t) => t.copyWith(
          status: UploadStatus.failed,
          error: 'Upload failed. Please try again.',
        ),
      );
    }
  }

  void _update(String id, UploadTask Function(UploadTask) updater) {
    if (!mounted) return;
    state = state.copyWith(
      tasks: state.tasks.map((t) => t.id == id ? updater(t) : t).toList(),
    );
  }
}

final uploadProvider = StateNotifierProvider<UploadNotifier, UploadQueueState>((
  ref,
) {
  return UploadNotifier(ref.watch(filesRepositoryProvider));
});
