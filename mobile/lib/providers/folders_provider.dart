import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/errors/exceptions.dart';
import '../data/models/file_item.dart';
import '../data/models/folder_model.dart';
import '../data/repositories/folders_repository.dart';
import 'core_providers.dart';

class FoldersState {
  const FoldersState({
    required this.query,
    this.folders = const [],
    this.loading = false,
    this.error,
  });

  final FolderQuery query;
  final List<Folder> folders;
  final bool loading;
  final String? error;

  bool get isEmpty => !loading && folders.isEmpty && error == null;

  FoldersState copyWith({
    FolderQuery? query,
    List<Folder>? folders,
    bool? loading,
    String? error,
    bool clearError = false,
  }) {
    return FoldersState(
      query: query ?? this.query,
      folders: folders ?? this.folders,
      loading: loading ?? this.loading,
      error: clearError ? null : error ?? this.error,
    );
  }
}

class FoldersNotifier extends StateNotifier<FoldersState> {
  FoldersNotifier(this._repository, FolderQuery query)
      : super(FoldersState(query: query));

  final FoldersRepository _repository;

  Future<void> load() async {
    state = state.copyWith(loading: true, clearError: true);
    try {
      final result = await _repository.list(state.query);
      if (mounted) {
        state = state.copyWith(folders: result.items, loading: false);
      }
    } on AppException catch (e) {
      if (mounted) state = state.copyWith(loading: false, error: e.message);
    }
  }

  Future<void> refresh() => load();

  Future<Folder> create(String name, {String? parentId}) async {
    final folder = await _repository.create(
      name: name,
      parentId: parentId ?? state.query.parentId,
      scope: state.query.scope,
    );
    await load();
    return folder;
  }

  Future<void> rename(String id, String name) async {
    await _repository.update(id, name: name);
    await load();
  }

  Future<void> move(String id, String? parentId) async {
    await _repository.update(
      id,
      parentId: parentId,
      clearParent: parentId == null,
    );
    await load();
  }

  Future<void> delete(String id) async {
    await _repository.delete(id);
    await load();
  }
}

final foldersProvider =
    StateNotifierProvider.family<FoldersNotifier, FoldersState, FolderQuery>(
  (ref, query) => FoldersNotifier(ref.watch(foldersRepositoryProvider), query),
);

final rootFoldersQuery = FolderQuery(scope: FileScope.private, parentId: null);
