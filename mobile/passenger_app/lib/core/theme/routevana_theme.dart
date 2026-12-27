import 'package:flutter/material.dart';

/// Canonical RouteVana 2.0 brand colors and WCAG 2.1 AA accessible theme tokens.
class RouteVanaColors {
  const RouteVanaColors._();

  // Official Brand Palette
  static const Color deepForest = Color(0xFF102D2B);
  static const Color ecoGreen = Color(0xFF25B779);
  static const Color mobilityBlue = Color(0xFF173B65);
  static const Color cloudMist = Color(0xFFF2F6F4);
  static const Color white = Color(0xFFFFFFFF);

  // Extended Surface & Accessible Semantic Tokens
  static const Color darkSurface = Color(0xFF163B38);
  static const Color lightBorder = Color(0xFFD6E2DC);
  static const Color darkBorder = Color(0xFF244F4B);
  static const Color mutedLight = Color(0xFF4B6360);
  static const Color mutedDark = Color(0xFFB3C7C3);

  // High-contrast light/dark foreground variants (>= 4.5:1 on surfaces)
  static const Color ecoGreenAccessibleLight = Color(0xFF116D45); // ~5.9:1 on white/cloudMist
  static const Color ecoGreenAccessibleDark = Color(0xFF6EE7B7);  // ~10.8:1 on darkSurface
  static const Color infoAccessibleDark = Color(0xFF93C5FD);      // ~8.7:1 on darkSurface

  static const Color trafficLowLight = ecoGreenAccessibleLight;
  static const Color trafficLowDark = ecoGreenAccessibleDark;
  static const Color trafficModerateLight = Color(0xFF92400E);    // ~7.4:1 on cloudMist
  static const Color trafficModerateDark = Color(0xFFFCD34D);     // ~11.1:1 on darkSurface
  static const Color trafficHeavyLight = Color(0xFFB91C1C);       // ~5.8:1 on cloudMist
  static const Color trafficHeavyDark = Color(0xFFFCA5A5);        // ~8.8:1 on darkSurface

  static Color ecoText(BuildContext context) =>
      Theme.of(context).brightness == Brightness.dark
          ? ecoGreenAccessibleDark
          : ecoGreenAccessibleLight;

  static Color infoText(BuildContext context) =>
      Theme.of(context).brightness == Brightness.dark
          ? infoAccessibleDark
          : mobilityBlue;

  static Color mutedText(BuildContext context) =>
      Theme.of(context).brightness == Brightness.dark
          ? mutedDark
          : mutedLight;

  static Color warningText(BuildContext context) =>
      Theme.of(context).brightness == Brightness.dark
          ? trafficModerateDark
          : trafficModerateLight;

  static Color dangerText(BuildContext context) =>
      Theme.of(context).brightness == Brightness.dark
          ? trafficHeavyDark
          : trafficHeavyLight;
}

class RouteVanaTheme {
  const RouteVanaTheme._();

  static TextTheme _buildTextTheme(Color primaryText, Color secondaryText) {
    const headingFallback = <String>['Space Grotesk', 'Inter', 'sans-serif'];
    const bodyFallback = <String>['Inter', 'sans-serif'];

    return TextTheme(
      displaySmall: TextStyle(
        fontFamily: 'Space Grotesk',
        fontFamilyFallback: headingFallback,
        fontSize: 30,
        fontWeight: FontWeight.w700,
        height: 1.2,
        color: primaryText,
      ),
      headlineSmall: TextStyle(
        fontFamily: 'Space Grotesk',
        fontFamilyFallback: headingFallback,
        fontSize: 22,
        fontWeight: FontWeight.w700,
        height: 1.25,
        color: primaryText,
      ),
      titleLarge: TextStyle(
        fontFamily: 'Space Grotesk',
        fontFamilyFallback: headingFallback,
        fontSize: 18,
        fontWeight: FontWeight.w600,
        height: 1.3,
        color: primaryText,
      ),
      titleMedium: TextStyle(
        fontFamily: 'Space Grotesk',
        fontFamilyFallback: headingFallback,
        fontSize: 16,
        fontWeight: FontWeight.w600,
        height: 1.35,
        color: primaryText,
      ),
      bodyLarge: TextStyle(
        fontFamily: 'Inter',
        fontFamilyFallback: bodyFallback,
        fontSize: 15,
        fontWeight: FontWeight.w400,
        height: 1.45,
        color: primaryText,
      ),
      bodyMedium: TextStyle(
        fontFamily: 'Inter',
        fontFamilyFallback: bodyFallback,
        fontSize: 14,
        fontWeight: FontWeight.w400,
        height: 1.45,
        color: secondaryText,
      ),
      labelLarge: TextStyle(
        fontFamily: 'Inter',
        fontFamilyFallback: bodyFallback,
        fontSize: 14,
        fontWeight: FontWeight.w600,
        color: primaryText,
      ),
    );
  }

  static ThemeData light() {
    const scheme = ColorScheme.light(
      primary: RouteVanaColors.ecoGreen,
      onPrimary: RouteVanaColors.deepForest,
      secondary: RouteVanaColors.mobilityBlue,
      onSecondary: RouteVanaColors.white,
      surface: RouteVanaColors.white,
      onSurface: RouteVanaColors.deepForest,
      onSurfaceVariant: RouteVanaColors.mutedLight,
      error: RouteVanaColors.trafficHeavyLight,
      onError: RouteVanaColors.white,
      outline: RouteVanaColors.lightBorder,
    );

    return ThemeData(
      useMaterial3: true,
      materialTapTargetSize: MaterialTapTargetSize.padded,
      colorScheme: scheme,
      scaffoldBackgroundColor: RouteVanaColors.cloudMist,
      textTheme: _buildTextTheme(
        RouteVanaColors.deepForest,
        RouteVanaColors.mutedLight,
      ),
      appBarTheme: const AppBarTheme(
        backgroundColor: RouteVanaColors.cloudMist,
        foregroundColor: RouteVanaColors.deepForest,
        elevation: 0,
        scrolledUnderElevation: 0,
      ),
      cardTheme: CardThemeData(
        color: RouteVanaColors.white,
        clipBehavior: Clip.antiAlias,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: const BorderSide(color: RouteVanaColors.lightBorder),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: RouteVanaColors.white,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: RouteVanaColors.lightBorder),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: RouteVanaColors.lightBorder),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(
            color: RouteVanaColors.ecoGreenAccessibleLight,
            width: 2,
          ),
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: RouteVanaColors.ecoGreen,
          foregroundColor: RouteVanaColors.deepForest,
          minimumSize: const Size(48, 48),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
          textStyle: const TextStyle(
            fontFamily: 'Inter',
            fontWeight: FontWeight.w600,
            fontSize: 15,
          ),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: RouteVanaColors.deepForest,
          minimumSize: const Size(48, 48),
          side: const BorderSide(color: RouteVanaColors.deepForest),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: RouteVanaColors.ecoGreenAccessibleLight,
          minimumSize: const Size(48, 48),
        ),
      ),
    );
  }

  static ThemeData dark() {
    const scheme = ColorScheme.dark(
      primary: RouteVanaColors.ecoGreen,
      onPrimary: RouteVanaColors.deepForest,
      secondary: RouteVanaColors.infoAccessibleDark,
      onSecondary: RouteVanaColors.deepForest,
      surface: RouteVanaColors.darkSurface,
      onSurface: RouteVanaColors.white,
      onSurfaceVariant: RouteVanaColors.mutedDark,
      error: RouteVanaColors.trafficHeavyDark,
      onError: RouteVanaColors.deepForest,
      outline: RouteVanaColors.darkBorder,
    );

    return ThemeData(
      useMaterial3: true,
      materialTapTargetSize: MaterialTapTargetSize.padded,
      colorScheme: scheme,
      scaffoldBackgroundColor: RouteVanaColors.deepForest,
      textTheme: _buildTextTheme(
        RouteVanaColors.white,
        RouteVanaColors.mutedDark,
      ),
      appBarTheme: const AppBarTheme(
        backgroundColor: RouteVanaColors.deepForest,
        foregroundColor: RouteVanaColors.white,
        elevation: 0,
        scrolledUnderElevation: 0,
      ),
      cardTheme: CardThemeData(
        color: RouteVanaColors.darkSurface,
        clipBehavior: Clip.antiAlias,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: const BorderSide(color: RouteVanaColors.darkBorder),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: RouteVanaColors.darkSurface,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: RouteVanaColors.darkBorder),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: RouteVanaColors.darkBorder),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(
            color: RouteVanaColors.ecoGreen,
            width: 2,
          ),
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: RouteVanaColors.ecoGreen,
          foregroundColor: RouteVanaColors.deepForest,
          minimumSize: const Size(48, 48),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
          textStyle: const TextStyle(
            fontFamily: 'Inter',
            fontWeight: FontWeight.w600,
            fontSize: 15,
          ),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: RouteVanaColors.white,
          minimumSize: const Size(48, 48),
          side: const BorderSide(color: RouteVanaColors.ecoGreenAccessibleDark),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: RouteVanaColors.ecoGreenAccessibleDark,
          minimumSize: const Size(48, 48),
        ),
      ),
    );
  }
}
