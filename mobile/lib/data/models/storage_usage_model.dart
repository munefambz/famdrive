import 'file_item.dart';

class StorageUsage {
  const StorageUsage({
    required this.usedBytes,
    required this.limitBytes,
    required this.sharedUsedBytes,
    required this.sharedLimitBytes,
    required this.breakdown,
  });

  final int usedBytes;
  final int limitBytes;
  final int sharedUsedBytes;
  final int sharedLimitBytes;
  final Map<FileKind, int> breakdown;

  double get progress => limitBytes <= 0 ? 0 : (usedBytes / limitBytes).clamp(0.0, 1.0);
  double get sharedProgress =>
      sharedLimitBytes <= 0 ? 0 : (sharedUsedBytes / sharedLimitBytes).clamp(0.0, 1.0);
  int get freeBytes => (limitBytes - usedBytes) > 0 ? limitBytes - usedBytes : 0;

  int kindBytes(FileKind kind) => breakdown[kind] ?? 0;

  factory StorageUsage.fromJson(Map<String, dynamic> json) {
    final rawBreakdown = json['breakdown'];
    final map = <FileKind, int>{};
    if (rawBreakdown is Map) {
      for (final entry in rawBreakdown.entries) {
        final kind = FileKindX.from(entry.key?.toString());
        final value = entry.value;
        map[kind] = value is int
            ? value
            : value is num
                ? value.toInt()
                : int.tryParse(value?.toString() ?? '') ?? 0;
      }
    }
    return StorageUsage(
      usedBytes: _int(json['used_bytes']),
      limitBytes: _int(json['limit_bytes']),
      sharedUsedBytes: _int(json['shared_used_bytes']),
      sharedLimitBytes: _int(json['shared_limit_bytes']),
      breakdown: map,
    );
  }

  factory StorageUsage.empty() => const StorageUsage(
        usedBytes: 0,
        limitBytes: 0,
        sharedUsedBytes: 0,
        sharedLimitBytes: 0,
        breakdown: {},
      );

  Map<String, dynamic> toJson() => {
        'used_bytes': usedBytes,
        'limit_bytes': limitBytes,
        'shared_used_bytes': sharedUsedBytes,
        'shared_limit_bytes': sharedLimitBytes,
        'breakdown': breakdown.map((k, v) => MapEntry(k.value, v)),
      };

  static int _int(Object? value) {
    if (value is int) return value;
    if (value is num) return value.toInt();
    if (value is String) return int.tryParse(value) ?? 0;
    return 0;
  }
}
