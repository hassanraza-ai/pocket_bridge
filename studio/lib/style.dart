import 'package:flutter/material.dart';

const ink = Color(0xff10242b);
const canvas = Color(0xfff1f5f4);
const mint = Color(0xff80f2c9);
const teal = Color(0xff006a56);
const muted = Color(0xff52676c);
const line = Color(0xffdce6e4);
const title = TextStyle(fontWeight: FontWeight.w700, fontSize: 23, letterSpacing: -.6);
const note = TextStyle(fontSize: 14, color: muted, height: 1.45);
const tag = TextStyle(fontSize: 12, fontWeight: FontWeight.w700, letterSpacing: 1.5);

Duration motion(BuildContext context) => MediaQuery.disableAnimationsOf(context)
    ? Duration.zero : const Duration(milliseconds: 160);

class Studio extends StatelessWidget {
  const Studio(this.home, {super.key});
  final Widget home;
  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'PocketBridge Studio', initialRoute: '/',
    debugShowCheckedModeBanner: false,
    theme: ThemeData(
      useMaterial3: true,
      scaffoldBackgroundColor: canvas,
      colorScheme: ColorScheme.fromSeed(seedColor: teal).copyWith(
        primary: teal, onSurface: ink, surface: Colors.white, secondaryContainer: mint),
      filledButtonTheme: FilledButtonThemeData(style: FilledButton.styleFrom(
        padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 15),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(15)))),
      dividerColor: line,
    ), home: home);
}

class Brand extends StatelessWidget {
  const Brand({super.key});
  @override
  Widget build(BuildContext context) => const Wrap(spacing: 10, runSpacing: 4, crossAxisAlignment: WrapCrossAlignment.center, children: [
    DecoratedBox(decoration: BoxDecoration(color: ink, borderRadius: BorderRadius.all(Radius.circular(12))),
      child: Padding(padding: EdgeInsets.all(9), child: Icon(Icons.phonelink_rounded, color: mint))),
    Text('PocketBridge', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold, letterSpacing: -.5)),
  ]);
}

class Panel extends StatelessWidget {
  const Panel(this.child, {this.dark = false, this.pad = 20, super.key});
  final Widget child;
  final bool dark;
  final double pad;
  @override
  Widget build(BuildContext context) => Container(
    width: double.infinity,
    decoration: BoxDecoration(
      borderRadius: BorderRadius.circular(23),
      border: dark ? null : Border.all(color: line),
      color: dark ? ink : Colors.white,
      gradient: dark ? const LinearGradient(colors: [ink, Color(0xff124942)],
          begin: Alignment.topLeft, end: Alignment.bottomRight) : null),
    padding: EdgeInsets.all(pad), child: child);
}
