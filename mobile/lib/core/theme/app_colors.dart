import 'package:flutter/material.dart';

/// The FamDrive palette. These values are exact and must not drift.
class AppColors {
  const AppColors._();

  static const Color background = Color(0xFFF8F9F7);
  static const Color primary = Color(0xFF315C48);
  static const Color secondary = Color(0xFFE8EFEA);
  static const Color text = Color(0xFF202820);
  static const Color secondaryText = Color(0xFF8A938C);
  static const Color white = Color(0xFFFFFFFF);
  static const Color borders = Color(0xFFE7EAE7);

  static const Color error = Color(0xFFB3261E);
  static const Color success = Color(0xFF315C48);
  static const Color warning = Color(0xFF9A6700);

  /// Soft tints derived from the palette for file type chips.
  static const Color imageTint = Color(0xFFE8EFEA);
  static const Color videoTint = Color(0xFFEDEAE7);
  static const Color documentTint = Color(0xFFE9EEF2);
  static const Color archiveTint = Color(0xFFF2EEE7);
  static const Color otherTint = Color(0xFFECEEEC);
}

/// Design tokens exposed through [ThemeData.extensions].
class FamDriveTokens extends ThemeExtension<FamDriveTokens> {
  const FamDriveTokens({
    required this.background,
    required this.primary,
    required this.secondary,
    required this.text,
    required this.secondaryText,
    required this.white,
    required this.borders,
    required this.cardRadius,
    required this.buttonRadius,
    required this.pagePadding,
    required this.gridSpacing,
  });

  final Color background;
  final Color primary;
  final Color secondary;
  final Color text;
  final Color secondaryText;
  final Color white;
  final Color borders;
  final double cardRadius;
  final double buttonRadius;
  final double pagePadding;
  final double gridSpacing;

  @override
  FamDriveTokens copyWith({
    Color? background,
    Color? primary,
    Color? secondary,
    Color? text,
    Color? secondaryText,
    Color? white,
    Color? borders,
    double? cardRadius,
    double? buttonRadius,
    double? pagePadding,
    double? gridSpacing,
  }) {
    return FamDriveTokens(
      background: background ?? this.background,
      primary: primary ?? this.primary,
      secondary: secondary ?? this.secondary,
      text: text ?? this.text,
      secondaryText: secondaryText ?? this.secondaryText,
      white: white ?? this.white,
      borders: borders ?? this.borders,
      cardRadius: cardRadius ?? this.cardRadius,
      buttonRadius: buttonRadius ?? this.buttonRadius,
      pagePadding: pagePadding ?? this.pagePadding,
      gridSpacing: gridSpacing ?? this.gridSpacing,
    );
  }

  @override
  FamDriveTokens lerp(ThemeExtension<FamDriveTokens>? other, double t) {
    if (other is! FamDriveTokens) return this;
    return FamDriveTokens(
      background: Color.lerp(background, other.background, t)!,
      primary: Color.lerp(primary, other.primary, t)!,
      secondary: Color.lerp(secondary, other.secondary, t)!,
      text: Color.lerp(text, other.text, t)!,
      secondaryText: Color.lerp(secondaryText, other.secondaryText, t)!,
      white: Color.lerp(white, other.white, t)!,
      borders: Color.lerp(borders, other.borders, t)!,
      cardRadius: cardRadius + (other.cardRadius - cardRadius) * t,
      buttonRadius: buttonRadius + (other.buttonRadius - buttonRadius) * t,
      pagePadding: pagePadding + (other.pagePadding - pagePadding) * t,
      gridSpacing: gridSpacing + (other.gridSpacing - gridSpacing) * t,
    );
  }
}

extension FamDriveTokensX on BuildContext {
  FamDriveTokens get tokens =>
      Theme.of(this).extension<FamDriveTokens>() ?? const FamDriveTokens(
            background: AppColors.background,
            primary: AppColors.primary,
            secondary: AppColors.secondary,
            text: AppColors.text,
            secondaryText: AppColors.secondaryText,
            white: AppColors.white,
            borders: AppColors.borders,
            cardRadius: 16,
            buttonRadius: 12,
            pagePadding: 20,
            gridSpacing: 16,
          );
}
