import 'package:dio/dio.dart' hide ProgressCallback;

import '../../core/api/api_endpoints.dart';
import '../../core/errors/exceptions.dart';
import '../models/api_list.dart';
import '../models/file_item.dart';
import '../models/upload_result.dart';
import '../services/api_client.dart';

class FileQuery {
  const FileQuery({
    this.scope = FileScope.private,
    this.folderId,
    this.page = 1,
    this.pageSize = 25,
    this.sort = 'created_at',
    this.order = 'desc',
    this.search,
    this.kind,
  });

  final FileScope scope;
  final String? folderId;
  final int page;
  final int pageSize;
  final String sort;
  final String order;
  final String? search;
  final String? kind;

  Map<String, dynamic> toQuery() => {
    'scope': scope.value,
    if (folderId != null && folderId!.isNotEmpty) 'folder_id': folderId,
    'page': page,
    'page_size': pageSize,
    'sort': sort,
    'order': order,
    if (search != null && search!.trim().isNotEmpty) 'search': search!.trim(),
    if (kind != null && kind!.isNotEmpty) 'kind': kind,
  };

  FileQuery copyWith({
    FileScope? scope,
    String? folderId,
    bool clearFolder = false,
    int? page,
    int? pageSize,
    String? sort,
    String? order,
    String? search,
    bool clearSearch = false,
    String? kind,
    bool clearKind = false,
  }) {
    return FileQuery(
      scope: scope ?? this.scope,
      folderId: clearFolder ? null : folderId ?? this.folderId,
      page: page ?? this.page,
      pageSize: pageSize ?? this.pageSize,
      sort: sort ?? this.sort,
      order: order ?? this.order,
      search: clearSearch ? null : search ?? this.search,
      kind: clearKind ? null : kind ?? this.kind,
    );
  }

  @override
  bool operator ==(Object other) =>
      other is FileQuery &&
      other.scope == scope &&
      other.folderId == folderId &&
      other.page == page &&
      other.pageSize == pageSize &&
      other.sort == sort &&
      other.order == order &&
      other.search == search &&
      other.kind == kind;

  @override
  int get hashCode =>
      Object.hash(scope, folderId, page, pageSize, sort, order, search, kind);
}

class FilesRepository {
  const FilesRepository(this._api);

  final ApiClient _api;

  Future<ApiList<FileItem>> list(FileQuery query) async {
    final response = await _api.get<Map<String, dynamic>>(
      ApiEndpoints.files,
      queryParameters: query.toQuery(),
    );
    return ApiList<FileItem>.fromJson(asMap(response.data), FileItem.fromJson);
  }

  Future<FileItem> getFile(String id) async {
    final response = await _api.get<Map<String, dynamic>>(
      ApiEndpoints.file(id),
    );
    return FileItem.fromJson(asMap(response.data));
  }

  Future<UploadResult> uploadFiles({
    required List<String> paths,
    required FileScope scope,
    String? folderId,
  }) async {
    final form = FormData();
    for (final path in paths) {
      form.files.add(MapEntry('files', await MultipartFile.fromFile(path)));
    }
    form.fields.addAll([
      MapEntry('scope', scope.value),
      if (folderId != null && folderId.isNotEmpty)
        MapEntry('folder_id', folderId),
    ]);
    final response = await _api.post<dynamic>(
      ApiEndpoints.filesUpload,
      data: form,
    );
    return UploadResult.fromJson(asMap(response.data));
  }

  /// Uploads one file so per-file progress is exact.
  Future<FileItem> uploadSingle({
    required String filename,
    String? path,
    Stream<List<int>> Function()? openRead,
    required int size,
    required FileScope scope,
    String? folderId,
    ProgressCallback? onSendProgress,
  }) async {
    final form = FormData();
    final MultipartFile multipart;
    if (path != null) {
      multipart = await MultipartFile.fromFile(path, filename: filename);
    } else if (openRead != null) {
      multipart = MultipartFile.fromStream(openRead, size, filename: filename);
    } else {
      throw ArgumentError('An upload path or stream is required.');
    }
    form.files.add(MapEntry('files', multipart));
    form.fields.addAll([
      MapEntry('scope', scope.value),
      if (folderId != null && folderId.isNotEmpty)
        MapEntry('folder_id', folderId),
    ]);
    final response = await _api.upload(
      ApiEndpoints.filesUpload,
      formData: form,
      onSendProgress: onSendProgress,
    );
    final result = UploadResult.fromJson(asMap(response.data));
    if (result.files.isEmpty) {
      final reason = result.failed.isNotEmpty
          ? result.failed.first.error
          : 'Upload failed.';
      throw ServerException(reason);
    }
    return FileItem.fromJson(result.files.first);
  }

  Future<FileItem> rename(String id, String newName) async {
    final response = await _api.patch<Map<String, dynamic>>(
      ApiEndpoints.file(id),
      data: {'original_filename': newName.trim()},
    );
    return FileItem.fromJson(asMap(response.data));
  }

  Future<FileItem> move(String id, String? folderId) async {
    final response = await _api.post<Map<String, dynamic>>(
      ApiEndpoints.fileMove(id),
      data: {'folder_id': folderId},
    );
    return FileItem.fromJson(asMap(response.data));
  }

  Future<void> delete(String id) async {
    await _api.delete(ApiEndpoints.file(id));
  }

  Future<void> download(
    FileItem file,
    String savePath, {
    ProgressCallback? onReceiveProgress,
  }) async {
    await _api.download(
      ApiEndpoints.fileDownload(file.id),
      savePath,
      onReceiveProgress: onReceiveProgress,
    );
  }

  Future<Map<String, String>> previewHeaders() => _api.previewHeaders();

  String previewUrl(String fileId) => ApiEndpoints.filePreview(fileId);

  String downloadUrl(String fileId) => ApiEndpoints.fileDownload(fileId);
}
