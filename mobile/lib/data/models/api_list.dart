/// Paged list wrapper from the API contract.
class ApiList<T> {
  const ApiList({
    required this.items,
    required this.total,
    required this.page,
    required this.pageSize,
    required this.hasMore,
  });

  final List<T> items;
  final int total;
  final int page;
  final int pageSize;
  final bool hasMore;

  factory ApiList.fromJson(
    Map<String, dynamic> json,
    T Function(Map<String, dynamic>) mapper,
  ) {
    final raw = json['items'];
    return ApiList<T>(
      items: raw is List
          ? raw
              .whereType<Map>()
              .map((e) => mapper(Map<String, dynamic>.from(e)))
              .toList()
          : const [],
      total: _int(json['total']),
      page: _int(json['page']),
      pageSize: _int(json['page_size']),
      hasMore: json['has_more'] == true,
    );
  }

  ApiList<T> copyWithItems(List<T> newItems) => ApiList(
        items: newItems,
        total: total,
        page: page,
        pageSize: pageSize,
        hasMore: hasMore,
      );

  static int _int(Object? value) {
    if (value is int) return value;
    if (value is num) return value.toInt();
    if (value is String) return int.tryParse(value) ?? 0;
    return 0;
  }
}
