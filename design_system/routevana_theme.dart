// RouteVana 2.0 — Canonical Flutter Design System Tokens
// Copied/imported into mobile/passenger_app/lib/core/theme/ during Phase 3.

import 'package:flutter/material.dart';

class RouteVanaColors {
  RouteVanaColors._();

  static const Color deepForest = Color(0xFF102D2B);
  static const Color ecoGreen = Color(0xFF25B779);
  static const Color mobilityBlue = Color(0xFF173B65);
  static const Color cloudMist = Color(0xFFF2F6F4);
  static const Color white = Color(0xFFFFFFFF);

  static const Color darkSurface = Color(0xFF163B38);
  static const Color lightBorder = Color(0xFFD6E2DC);
  static const Color darkBorder = Color(0xFF244F4B);

  static const Color trafficLow = ecoGreen;
  static const Color trafficModerate = Color(0xFFF59E0B);
  static const Color trafficHeavy = Color(0xFFDC2626);
}

class RouteVanaTheme {
  RouteVanaTheme._();

  static ThemeData light() {
    const scheme = ColorScheme.light(
      primary: RouteVanaColors.ecoGreen,
      onPrimary: RouteVanaColors.white,
      secondary: RouteVanaColors.mobilityBlue,
      onSecondary: RouteVanaColors.white,
      surface: RouteVanaColors.white,
      onSurface: RouteVanaColors.deepForest,
      outline: RouteVanaColors.lightBorder,
    );

    return ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      scaffoldBackgroundColor: RouteVanaColors.cloudMist,
      fontFamily: 'Inter',
      appBarTheme: const AppBarTheme(
        backgroundColor: RouteVanaColors.cloudMist,
        foregroundColor: RouteVanaColors.deepForest,
        elevation: 0,
      ),
      cardTheme: CardThemeData(
        color: RouteVanaColors.white,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: const BorderSide(color: RouteVanaColors.lightBorder),
        ),
      ),
    );
  }

  static ThemeData dark() {
    const scheme = ColorScheme.dark(
      primary: RouteVanaColors.ecoGreen,
      onPrimary: RouteVanaColors.deepForest,
      secondary: RouteVanaColors.mobilityBlue,
      onSecondary: RouteVanaColors.white,
      surface: RouteVanaColors.darkSurface,
      onSurface: RouteVanaColors.white,
      outline: RouteVanaColors.darkBorder,
    );

    return ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      scaffoldBackgroundColor: RouteVanaColors.deepForest,
      fontFamily: 'Inter',
      appBarTheme: const AppBarTheme(
        backgroundColor: RouteVanaColors.deepForest,
        foregroundColor: RouteVanaColors.white,
        elevation: 0,
      ),
      cardTheme: CardThemeData(
        color: RouteVanaColors.darkSurface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: const BorderSide(color: RouteVanaColors.darkBorder),
        ),
      ),
    );
  }
}
