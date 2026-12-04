import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:open_filex/open_filex.dart';
import 'package:path_provider/path_provider.dart';

import '../core/errors/exceptions.dart';
import '../data/models/file_item.dart';
import '../data/repositories/files_repository.dart';
import 'core_providers.dart';

class DownloadProgress {
  const DownloadProgress({
    this.progress = 0,
    this.downloading = false,
    this.error,
    this.localPath,
  });

  final double progress;
  final bool downloading;
  final String? error;
  final String? localPath;

  DownloadProgress copyWith({
    double? progress,
    bool? downloading,
    String? error,
    bool clearError = false,
    String? localPath,
  }) {
    return DownloadProgress(
      progress: progress ?? this.progress,
      downloading: downloading ?? this.downloading,
      error: clearError ? null : error ?? this.error,
      localPath: localPath ?? this.localPath,
    );
  }
}

class DownloadNotifier extends StateNotifier<Map<String, DownloadProgress>> {
  DownloadNotifier(this._repository) : super(const {});

  final FilesRepository _repository;

  /// Downloads to a temporary file, then asks the OS to open it externally.
  Future<OpenResult?> downloadAndOpen(FileItem file) async {
    _set(file.id, const DownloadProgress(progress: 0.01, downloading: true));
    try {
      final directory = await getTemporaryDirectory();
      final safeName = file.originalFilename.replaceAll(RegExp(r'[^\w.\-]'), '_');
      final filename = safeName.isEmpty ? 'famdrive-file' : safeName;
      final path = '${directory.path}/${DateTime.now().microsecondsSinceEpoch}_$filename';

      await _repository.download(
        file,
        path,
        onReceiveProgress: (received, total) {
          if (total <= 0) return;
          _set(file.id, DownloadProgress(
            progress: (received / total).clamp(0.0, 1.0),
            downloading: true,
          ));
        },
      );

      _set(file.id, DownloadProgress(
        progress: 1,
        downloading: false,
        localPath: path,
      ));
      return OpenFilex.open(path, type: file.mimeType);
    } on AppException catch (e) {
      _set(file.id, DownloadProgress(error: e.message));
      return null;
    } catch (_) {
      _set(file.id, const DownloadProgress(error: 'Could not download this file.'));
      return null;
    }
  }

  void clear(String id) {
    if (!mounted) return;
    final next = Map<String, DownloadProgress>.from(state)..remove(id);
    state = next;
  }

  void _set(String id, DownloadProgress value) {
    if (!mounted) return;
    state = {...state, id: value};
  }
}

final downloadProvider =
    StateNotifierProvider<DownloadNotifier, Map<String, DownloadProgress>>((ref) {
  return DownloadNotifier(ref.watch(filesRepositoryProvider));
});
