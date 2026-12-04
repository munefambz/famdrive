import 'package:flutter/widgets.dart';

import '../../core/theme/app_spacing.dart';

bool isWide(BuildContext context) => MediaQuery.sizeOf(context).width >= 720;

class ResponsiveCenter extends StatelessWidget {
  const ResponsiveCenter({
    super.key,
    required this.child,
    this.padding = AppSpacing.m,
    this.maxWidth = AppSpacing.maxContentWidth,
  });

  final Widget child;
  final double padding;
  final double maxWidth;

  @override
  Widget build(BuildContext context) {
    return Align(
      alignment: Alignment.topCenter,
      child: ConstrainedBox(
        constraints: BoxConstraints(maxWidth: maxWidth),
        child: Padding(
          padding: EdgeInsets.symmetric(horizontal: padding),
          child: child,
        ),
      ),
    );
  }
}

SliverGridDelegate fileGridDelegate(BuildContext context) {
  final width = MediaQuery.sizeOf(context).width;
  final crossAxisCount = width >= 1100 ? 5 : width >= 720 ? 4 : width >= 480 ? 3 : 2;
  return SliverGridDelegateWithFixedCrossAxisCount(
    crossAxisCount: crossAxisCount,
    crossAxisSpacing: AppSpacing.s,
    mainAxisSpacing: AppSpacing.s,
    childAspectRatio: 0.82,
  );
}
