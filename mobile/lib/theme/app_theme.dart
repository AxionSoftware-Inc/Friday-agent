import 'package:flutter/material.dart';

/// Single source of truth for the visual language of Friday.
abstract final class AppColors {
  static const ink = Color(0xff172033);
  static const muted = Color(0xff738096);
  static const violet = Color(0xff6758e8);
  static const violetSoft = Color(0xffeeeaff);
  static const canvas = Color(0xfff7f8fc);
  static const line = Color(0xffe9ebf2);
  static const border = Color(0xffe1e4ed);
  static const chipBorder = Color(0xffe5e7ef);
  static const danger = Color(0xffb63c4d);
  static const dangerSoft = Color(0xffffeef0);
  static const mint = Color(0xff22b892);
  static const white = Colors.white;
  static const avatarStart = Color(0xff7566f5);
  static const avatarEnd = Color(0xff4b9df8);
}

abstract final class AppSpacing {
  static const xs = 4.0;
  static const sm = 8.0;
  static const md = 12.0;
  static const lg = 16.0;
  static const xl = 20.0;
  static const xxl = 24.0;
}

abstract final class AppRadius {
  static const sm = 10.0;
  static const md = 14.0;
  static const lg = 18.0;
  static const xl = 22.0;
  static const pill = 999.0;
}

abstract final class AppMotion {
  static const fast = Duration(milliseconds: 140);
  static const normal = Duration(milliseconds: 220);
  static const slow = Duration(milliseconds: 360);
  static const curve = Curves.easeOutCubic;
}

abstract final class AppTheme {
  static ThemeData get light => ThemeData(
    colorScheme: const ColorScheme.light(
      primary: Color(0xff111111),
      onPrimary: Colors.white,
      surface: Colors.white,
      onSurface: Color(0xff111111),
      surfaceContainerHighest: Color(0xfff4f4f5),
      outline: Color(0xffdedee2),
      outlineVariant: Color(0xffe9e9ec),
      onSurfaceVariant: Color(0xff71717a),
    ),
    useMaterial3: true,
    scaffoldBackgroundColor: const Color(0xfff7f7f8),
    splashFactory: InkSparkle.splashFactory,
    dividerColor: const Color(0xffe9e9ec),
    textTheme: const TextTheme(
      titleLarge: TextStyle(
        fontSize: 22,
        fontWeight: FontWeight.w800,
        color: Color(0xff111111),
      ),
      titleMedium: TextStyle(
        fontSize: 16,
        fontWeight: FontWeight.w700,
        color: Color(0xff111111),
      ),
      bodyLarge: TextStyle(
        fontSize: 14,
        height: 1.45,
        color: Color(0xff111111),
      ),
      bodyMedium: TextStyle(
        fontSize: 13,
        height: 1.4,
        color: Color(0xff71717a),
      ),
      labelLarge: TextStyle(fontWeight: FontWeight.w700),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: Colors.white,
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(AppRadius.lg),
        borderSide: BorderSide.none,
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(AppRadius.lg),
        borderSide: BorderSide.none,
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(AppRadius.lg),
        borderSide: const BorderSide(color: Color(0xff111111), width: 1.5),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: const Color(0xff111111),
        foregroundColor: Colors.white,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppRadius.md),
        ),
      ),
    ),
  );

  static ThemeData get dark => ThemeData(
    colorScheme: const ColorScheme.dark(
      primary: Colors.white,
      onPrimary: Color(0xff111111),
      surface: Color(0xff171717),
      onSurface: Color(0xfff5f5f5),
      surfaceContainerHighest: Color(0xff242424),
      outline: Color(0xff3a3a3a),
      outlineVariant: Color(0xff303030),
      onSurfaceVariant: Color(0xffa1a1aa),
    ),
    useMaterial3: true,
    scaffoldBackgroundColor: const Color(0xff101010),
    splashFactory: InkSparkle.splashFactory,
    dividerColor: const Color(0xff303030),
    textTheme: const TextTheme(
      titleLarge: TextStyle(
        fontSize: 22,
        fontWeight: FontWeight.w800,
        color: Color(0xfff5f5f5),
      ),
      titleMedium: TextStyle(
        fontSize: 16,
        fontWeight: FontWeight.w700,
        color: Color(0xfff5f5f5),
      ),
      bodyLarge: TextStyle(
        fontSize: 14,
        height: 1.45,
        color: Color(0xfff5f5f5),
      ),
      bodyMedium: TextStyle(
        fontSize: 13,
        height: 1.4,
        color: Color(0xffa1a1aa),
      ),
      labelLarge: TextStyle(fontWeight: FontWeight.w700),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: const Color(0xff242424),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(AppRadius.lg),
        borderSide: BorderSide.none,
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(AppRadius.lg),
        borderSide: BorderSide.none,
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(AppRadius.lg),
        borderSide: const BorderSide(color: Colors.white, width: 1.5),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: Colors.white,
        foregroundColor: const Color(0xff111111),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppRadius.md),
        ),
      ),
    ),
  );
}
