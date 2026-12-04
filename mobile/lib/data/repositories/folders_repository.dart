import '../../core/api/api_endpoints.dart';
import '../models/api_list.dart';
import '../models/file_item.dart';
import '../models/folder_model.dart';
import '../services/api_client.dart';

class FolderQuery {
  const FolderQuery({
    this.scope = FileScope.private,
    this.parentId,
    this.page = 1,
    this.pageSize = 100,
  });

  final FileScope scope;
  final String? parentId;
  final int page;
  final int pageSize;

  Map<String, dynamic> toQuery() => {
        'scope': scope.value,
        if (parentId != null && parentId!.isNotEmpty) 'folder_id': parentId,
        'page': page,
        'page_size': pageSize,
      };

  @override
  bool operator ==(Object other) =>
      other is FolderQuery &&
      other.scope == scope &&
      other.parentId == parentId &&
      other.page == page &&
      other.pageSize == pageSize;

  @override
  int get hashCode => Object.hash(scope, parentId, page, pageSize);
}

class FoldersRepository {
  const FoldersRepository(this._api);

  final ApiClient _api;

  Future<ApiList<Folder>> list(FolderQuery query) async {
    final response = await _api.get<Map<String, dynamic>>(
      ApiEndpoints.folders,
      queryParameters: query.toQuery(),
    );
    return ApiList<Folder>.fromJson(asMap(response.data), Folder.fromJson);
  }

  Future<Folder> getFolder(String id) async {
    final response = await _api.get<Map<String, dynamic>>(ApiEndpoints.folder(id));
    return Folder.fromJson(asMap(response.data));
  }

  Future<Folder> create({
    required String name,
    String? parentId,
    FileScope scope = FileScope.private,
  }) async {
    final response = await _api.post<Map<String, dynamic>>(
      ApiEndpoints.folders,
      data: {
        'name': name.trim(),
        'parent_id': parentId,
        'scope': scope.value,
      },
    );
    return Folder.fromJson(asMap(response.data));
  }

  Future<Folder> update(
    String id, {
    String? name,
    String? parentId,
    bool clearParent = false,
  }) async {
    final data = <String, dynamic>{};
    if (name != null) data['name'] = name.trim();
    if (clearParent) {
      data['parent_id'] = null;
    } else if (parentId != null) {
      data['parent_id'] = parentId;
    }
    final response = await _api.patch<Map<String, dynamic>>(
      ApiEndpoints.folder(id),
      data: data,
    );
    return Folder.fromJson(asMap(response.data));
  }

  Future<void> delete(String id) async {
    await _api.delete(ApiEndpoints.folder(id));
  }
}
