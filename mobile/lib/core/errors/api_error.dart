import 'dart:convert';

/// Extracts the API contract's `detail` field from any Dio response body.
String detailFromResponse(Object? data) {
  if (data == null) return '';
  if (data is String) {
    if (data.trim().isEmpty) return '';
    try {
      final decoded = jsonDecode(data);
      return detailFromResponse(decoded);
    } catch (_) {
      return data.trim();
    }
  }
  if (data is Map) {
    final detail = data['detail'];
    if (detail is String) return detail.trim();
    if (detail is List) {
      final parts = detail.whereType<String>().map((e) => e.trim()).toList();
      if (parts.isNotEmpty) return parts.join(' ');
    }
    final message = data['message'];
    if (message is String) return message.trim();
  }
  return '';
}
