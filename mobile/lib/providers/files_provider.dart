import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/constants/app_constants.dart';
import '../core/errors/exceptions.dart';
import '../data/models/file_item.dart';
import '../data/repositories/files_repository.dart';
import 'core_providers.dart';

class FilesState {
  const FilesState({
    required this.query,
    this.files = const [],
    this.loading = false,
    this.loadingMore = false,
    this.hasMore = true,
    this.page = 1,
    this.error,
  });

  final FileQuery query;
  final List<FileItem> files;
  final bool loading;
  final bool loadingMore;
  final bool hasMore;
  final int page;
  final String? error;

  bool get isEmpty => !loading && files.isEmpty && error == null;

  FilesState copyWith({
    FileQuery? query,
    List<FileItem>? files,
    bool? loading,
    bool? loadingMore,
    bool? hasMore,
    int? page,
    String? error,
    bool clearError = false,
  }) {
    return FilesState(
      query: query ?? this.query,
      files: files ?? this.files,
      loading: loading ?? this.loading,
      loadingMore: loadingMore ?? this.loadingMore,
      hasMore: hasMore ?? this.hasMore,
      page: page ?? this.page,
      error: clearError ? null : error ?? this.error,
    );
  }
}

class FilesNotifier extends StateNotifier<FilesState> {
  FilesNotifier(this._repository, FileQuery query)
      : super(FilesState(query: query));

  final FilesRepository _repository;

  Future<void> load() async {
    state = state.copyWith(loading: true, clearError: true);
    try {
      final result = await _repository.list(state.query.copyWith(page: 1));
      if (!mounted) return;
      state = state.copyWith(
        files: result.items,
        page: result.page,
        hasMore: result.hasMore,
        loading: false,
      );
    } on AppException catch (e) {
      if (mounted) state = state.copyWith(loading: false, error: e.message);
    }
  }

  Future<void> refresh() => load();

  Future<void> loadMore() async {
    if (state.loading || state.loadingMore || !state.hasMore) return;
    state = state.copyWith(loadingMore: true);
    try {
      final next = state.page + 1;
      final result = await _repository.list(state.query.copyWith(page: next));
      if (!mounted) return;
      state = state.copyWith(
        files: [...state.files, ...result.items],
        page: result.page,
        hasMore: result.hasMore,
        loadingMore: false,
      );
    } on AppException catch (e) {
      if (mounted) state = state.copyWith(loadingMore: false, error: e.message);
    }
  }

  void setSearch(String? value) {
    state = state.copyWith(
      query: state.query.copyWith(
        search: (value == null || value.trim().isEmpty) ? null : value.trim(),
        page: 1,
      ),
    );
  }

  void setSort(String sort, String order) {
    state = state.copyWith(
      query: state.query.copyWith(sort: sort, order: order, page: 1),
    );
  }

  void setKind(String? kind) {
    state = state.copyWith(
      query: state.query.copyWith(
        kind: (kind == null || kind.isEmpty) ? null : kind,
        page: 1,
      ),
    );
  }

  void setFolder(String? folderId) {
    state = state.copyWith(
      query: state.query.copyWith(
        folderId: folderId,
        clearFolder: folderId == null,
        page: 1,
      ),
      files: const [],
    );
  }

  Future<void> rename(String id, String newName) async {
    final updated = await _repository.rename(id, newName);
    _replace(updated);
  }

  Future<void> move(String id, String? folderId) async {
    final updated = await _repository.move(id, folderId);
    if (folderId == state.query.folderId) {
      _replace(updated);
    } else {
      await load();
    }
  }

  Future<void> delete(String id) async {
    await _repository.delete(id);
    state = state.copyWith(
      files: state.files.where((f) => f.id != id).toList(),
    );
  }

  void addUploaded(FileItem file) {
    if (file.folderId != state.query.folderId) return;
    if (state.files.any((f) => f.id == file.id)) return;
    state = state.copyWith(files: [file, ...state.files]);
  }

  void _replace(FileItem file) {
    state = state.copyWith(
      files: state.files.map((f) => f.id == file.id ? file : f).toList(),
    );
  }
}

final filesProvider = StateNotifierProvider.family<FilesNotifier, FilesState, FileQuery>(
  (ref, query) => FilesNotifier(ref.watch(filesRepositoryProvider), query),
);

/// Convenience query for the Home dashboard's recent files.
final recentFilesQuery = FileQuery(
  scope: FileScope.private,
  page: 1,
  pageSize: AppConstants.smallPageSize,
);
