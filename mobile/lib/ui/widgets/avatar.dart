import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/formatters.dart';
import '../../providers/auth_provider.dart';

class Avatar extends ConsumerWidget {
  const Avatar({
    super.key,
    required this.name,
    this.avatarUrl,
    this.size = 44,
  });

  final String name;
  final String? avatarUrl;
  final double size;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final radius = Radius.circular(size / 2);
    final initials = Formatters.initials(name);

    if (avatarUrl != null && avatarUrl!.isNotEmpty) {
      final headers = ref.watch(previewHeadersProvider).valueOrNull ?? const <String, String>{};
      return ClipRRect(
        borderRadius: BorderRadius.all(radius),
        child: CachedNetworkImage(
          imageUrl: avatarUrl!,
          httpHeaders: headers,
          width: size,
          height: size,
          fit: BoxFit.cover,
          placeholder: (_, __) => _Initials(initials: initials, size: size),
          errorWidget: (_, __, ___) => _Initials(initials: initials, size: size),
        ),
      );
    }
    return _Initials(initials: initials, size: size);
  }
}

class _Initials extends StatelessWidget {
  const _Initials({required this.initials, required this.size});

  final String initials;
  final double size;

  @override
  Widget build(BuildContext context) {
    return Container(
      height: size,
      width: size,
      decoration: const BoxDecoration(
        color: AppColors.secondary,
        shape: BoxShape.circle,
      ),
      alignment: Alignment.center,
      child: Text(
        initials,
        style: AppTextStyles.bodyMedium.copyWith(
          color: AppColors.primary,
          fontSize: size * 0.34,
        ),
      ),
    );
  }
}
