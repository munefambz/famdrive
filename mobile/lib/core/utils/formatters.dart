import 'package:intl/intl.dart';

class Formatters {
  const Formatters._();

  static final NumberFormat _number = NumberFormat.decimalPattern('en_US');

  /// Human readable byte sizes, e.g. 1.4 MB.
  static String bytes(int value) {
    if (value <= 0) return '0 B';
    const units = ['B', 'KB', 'MB', 'GB', 'TB'];
    double size = value.toDouble();
    int unit = 0;
    while (size >= 1024 && unit < units.length - 1) {
      size /= 1024;
      unit++;
    }
    final text = unit == 0
        ? size.toStringAsFixed(0)
        : size >= 100
            ? size.toStringAsFixed(0)
            : size.toStringAsFixed(1);
    return '$text ${units[unit]}';
  }

  static String number(int value) => _number.format(value);

  static String date(DateTime? value) {
    if (value == null) return '—';
    final local = value.toLocal();
    final now = DateTime.now();
    final sameDay = local.year == now.year &&
        local.month == now.month &&
        local.day == now.day;
    if (sameDay) return 'Today, ${DateFormat.jm().format(local)}';
    final yesterday = now.subtract(const Duration(days: 1));
    if (local.year == yesterday.year &&
        local.month == yesterday.month &&
        local.day == yesterday.day) {
      return 'Yesterday, ${DateFormat.jm().format(local)}';
    }
    return DateFormat('d MMM y, HH:mm').format(local);
  }

  static String shortDate(DateTime? value) {
    if (value == null) return '—';
    return DateFormat('d MMM y').format(value.toLocal());
  }

  static String initials(String fullName) {
    final parts = fullName.trim().split(RegExp(r'\s+')).where((p) => p.isNotEmpty);
    if (parts.isEmpty) return '?';
    if (parts.length == 1) return parts.first.substring(0, parts.first.length > 1 ? 2 : 1).toUpperCase();
    return '${parts.first[0]}${parts.last[0]}'.toUpperCase();
  }

  static String titleCase(String value) {
    if (value.isEmpty) return value;
    return value[0].toUpperCase() + value.substring(1).toLowerCase();
  }

  static String fileExtension(String filename) {
    final dot = filename.lastIndexOf('.');
    if (dot < 0 || dot == filename.length - 1) return 'FILE';
    return filename.substring(dot + 1).toUpperCase();
  }

  static String percent(double value) => '${(value * 100).round()}%';
}

DateTime? parseDate(Object? value) {
  if (value == null) return null;
  if (value is DateTime) return value;
  if (value is String) return DateTime.tryParse(value)?.toLocal();
  return null;
}
