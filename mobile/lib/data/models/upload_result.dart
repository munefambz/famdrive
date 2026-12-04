class FailedUpload {
  const FailedUpload({required this.filename, required this.error});

  final String filename;
  final String error;

  factory FailedUpload.fromJson(Map<String, dynamic> json) => FailedUpload(
        filename: json['filename']?.toString() ?? 'Unknown file',
        error: json['error']?.toString() ?? 'Upload failed.',
      );
}

class UploadResult {
  const UploadResult({required this.files, required this.failed});

  final List<Map<String, dynamic>> files;
  final List<FailedUpload> failed;

  bool get hasFailures => failed.isNotEmpty;

  factory UploadResult.fromJson(Map<String, dynamic> json) {
    final rawFiles = json['files'];
    final rawFailed = json['failed'];
    return UploadResult(
      files: rawFiles is List
          ? rawFiles
              .whereType<Map>()
              .map((e) => Map<String, dynamic>.from(e))
              .toList()
          : const [],
      failed: rawFailed is List
          ? rawFailed
              .whereType<Map>()
              .map((e) => FailedUpload.fromJson(Map<String, dynamic>.from(e)))
              .toList()
          : const [],
    );
  }
}
