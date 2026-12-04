import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_spacing.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/formatters.dart';

class StorageBar extends StatelessWidget {
  const StorageBar({
    super.key,
    required this.used,
    required this.limit,
    this.label,
    this.showLabels = true,
  });

  final int used;
  final int limit;
  final String? label;
  final bool showLabels;

  @override
  Widget build(BuildContext context) {
    final progress = limit <= 0 ? 0.0 : (used / limit).clamp(0.0, 1.0);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (label != null)
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(label!, style: AppTextStyles.label),
              Text(
                Formatters.percent(progress),
                style: AppTextStyles.caption.copyWith(
                  color: AppColors.primary,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ],
          ),
        if (label != null) const SizedBox(height: AppSpacing.s),
        ClipRRect(
          borderRadius: BorderRadius.circular(100),
          child: SizedBox(
            height: 8,
            child: LinearProgressIndicator(
              value: progress,
              backgroundColor: AppColors.secondary,
              color: AppColors.primary,
              minHeight: 8,
            ),
          ),
        ),
        if (showLabels) ...[
          const SizedBox(height: AppSpacing.s),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text('${Formatters.bytes(used)} used', style: AppTextStyles.caption),
              Text('${Formatters.bytes(limit)} total', style: AppTextStyles.caption),
            ],
          ),
        ],
      ],
    );
  }
}
