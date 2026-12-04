import 'file_item.dart';
import 'folder_model.dart';

class SharedData {
  const SharedData({required this.folders, required this.files});

  final List<Folder> folders;
  final List<FileItem> files;

  factory SharedData.fromJson(Map<String, dynamic> json) {
    final rawFolders = json['folders'];
    final rawFiles = json['files'];
    return SharedData(
      folders: rawFolders is List
          ? rawFolders
              .whereType<Map>()
              .map((e) => Folder.fromJson(Map<String, dynamic>.from(e)))
              .toList()
          : const [],
      files: rawFiles is List
          ? rawFiles
              .whereType<Map>()
              .map((e) => FileItem.fromJson(Map<String, dynamic>.from(e)))
              .toList()
          : const [],
    );
  }

  factory SharedData.empty() => const SharedData(folders: [], files: []);
}
