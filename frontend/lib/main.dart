import 'package:flutter/material.dart';

import 'access.dart';
import 'api.dart';

void main() => runApp(const Scope());

ThemeData theme(Brightness brightness) {
  final dark = brightness == Brightness.dark;
  final ink = dark ? const Color(0xfffdfdfd) : const Color(0xff0a0a0a);
  final canvas = dark ? const Color(0xff111111) : Colors.white;
  final outline = OutlineInputBorder(
    borderRadius: BorderRadius.circular(14),
    borderSide: const BorderSide(color: Color(0xff858585)),
  );
  return ThemeData(
    fontFamily: "Inter",
    brightness: brightness,
    scaffoldBackgroundColor: canvas,
    colorScheme: ColorScheme.fromSeed(
      seedColor: ink,
      brightness: brightness,
      surface: canvas,
      primary: ink,
      onPrimary: canvas,
      secondaryContainer: ink,
      onSecondaryContainer: canvas,
    ),
    inputDecorationTheme: InputDecorationTheme(
      border: outline,
      enabledBorder: outline,
      focusedBorder: outline.copyWith(
        borderSide: BorderSide(color: ink, width: 2),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size(0, 52),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      ),
    ),
  );
}

class Scope extends StatelessWidget {
  const Scope({super.key, this.api});
  final ScopeApi? api;
  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'Scope',
    debugShowCheckedModeBanner: false,
    theme: theme(Brightness.light),
    darkTheme: theme(Brightness.dark),
    home: Access(api: api),
  );
}
