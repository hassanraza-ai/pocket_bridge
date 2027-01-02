import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'core.dart';
import 'style.dart';

const tools = [
  ('Camera', Icons.videocam_outlined), ('Microphone', Icons.mic_none_rounded),
  ('Touchpad', Icons.mouse_outlined), ('Keyboard', Icons.keyboard_outlined),
  ('Motion', Icons.screen_rotation_rounded), ('Location', Icons.location_on_outlined),
  ('Battery', Icons.battery_charging_full), ('Light', Icons.light_mode_outlined),
  ('Proximity', Icons.sensors), ('Phone speaker', Icons.speaker_outlined),
  ('Gamepad', Icons.sports_esports_outlined), ('Drawing tablet', Icons.draw_outlined),
  ('Bluetooth & hotspot', Icons.settings_bluetooth), ('Extended display · Sway', Icons.desktop_windows_outlined),
  ('Files & text', Icons.folder_open), ('Slide remote', Icons.slideshow),
  ('Media remote', Icons.play_circle_outline),
];
const presets = [
  ('Mic only', 2, Icons.mic_none_rounded), ('Video call', 3, Icons.video_call_outlined),
  ('Mouse & keys', 12, Icons.mouse_outlined), ('Mic + controls', 14, Icons.headset_mic_outlined),
  ('Gamepad', 1024, Icons.sports_esports_outlined), ('Drawing tablet', 2048, Icons.draw_outlined)
];

class Picker extends StatefulWidget {
  const Picker(this.core, this.initial, this.apply, {super.key});
  final Core core;
  final Map<String, dynamic> initial;
  final Future<void> Function(int) apply;
  @override
  State<Picker> createState() => _PickerState();
}

class _PickerState extends State<Picker> {
  late int mask = widget.initial['mask'] as int;
  late final int available = widget.initial['available'] as int;
  bool saving = false;
  void choose(int bits, {bool preset = false}) {
    final next = widget.core.select(mask, bits, available, preset ? 1 : 0);
    if (next != Core.invalid && !saving) setState(() => mask = next);
  }

  Future<void> save() async {
    setState(() => saving = true);
    try {
      await widget.apply(mask);
    } catch (_) {
      if (mounted) {
        setState(() => saving = false);
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Unable to apply. Use the device switches.')));
      }
    }
  }

  Widget tile((String, int, IconData) p, double width) {
    final on = mask == p.$2;
    return SizedBox(width: width, child: Semantics(
      selected: on,
      child: Material(color: on ? ink : Colors.white, animationDuration: motion(context),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(17), side: BorderSide(color: on ? ink : line)),
        child: InkWell(borderRadius: BorderRadius.circular(17), onTap: () => choose(p.$2, preset: true),
          child: Padding(padding: const EdgeInsets.all(14), child: Column(
            crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [Icon(p.$3, color: on ? mint : teal), const Spacer(),
                if (on) const Icon(Icons.check_circle, color: mint, size: 19)]),
              const SizedBox(height: 10),
              Text(p.$1, style: TextStyle(fontWeight: FontWeight.w600, color: on ? Colors.white : ink)),
            ]))))));
  }

  Widget group(String name, int first, int end) =>
      available & ((1 << end) - (1 << first)) == 0 ? const SizedBox.shrink() : Column(
    crossAxisAlignment: CrossAxisAlignment.start, children: [
      const SizedBox(height: 23), Text(name, style: title),
      if (first == 9) const Text('These tools run alone. Picking one replaces the current selection.', style: note),
      const SizedBox(height: 12),
      Panel(Column(children: [
        for (var i = first; i < end; i++)
          if (available & (1 << i) != 0)
            SwitchListTile(
              secondary: Icon(tools[i].$2, color: teal),
              title: Text(tools[i].$1),
              value: mask & (1 << i) != 0,
              onChanged: (_) => choose(1 << i)),
      ]), pad: 4),
    ]);

  @override
  Widget build(BuildContext context) {
    final selected = [for (var i = 0; i < tools.length; i++) if (mask & (1 << i) != 0) tools[i].$1];
    final heading = Text(selected.isEmpty ? 'What will you share?' : selected.join('  ·  '),
        style: title.copyWith(color: Colors.white));
    return Scaffold(
      bottomNavigationBar: Material(color: Colors.white, child: SafeArea(top: false, child: Padding(
        padding: const EdgeInsets.fromLTRB(18, 12, 18, 12),
        child: FilledButton(onPressed: saving ? null : save, child: Text('Apply selection (${selected.length})', textAlign: TextAlign.center))))),
      body: SafeArea(bottom: false, child: Center(child: ConstrainedBox(constraints: const BoxConstraints(maxWidth: 660),
        child: ListView(padding: const EdgeInsets.fromLTRB(18, 12, 18, 24), children: [
          Row(children: [
            const Expanded(child: Brand()),
            IconButton(tooltip: 'Cancel', onPressed: () => Navigator.maybePop(context).then((popped) {
              if (!popped) SystemNavigator.pop();
            }), icon: const Icon(Icons.close)),
          ]),
          const SizedBox(height: 16),
          Panel(Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(widget.initial['paired'] == true ? 'CONNECTED' : 'DEVICE PICKER', style: tag.copyWith(color: mint)),
            const SizedBox(height: 10),
            if (MediaQuery.disableAnimationsOf(context))
              heading
            else
              AnimatedSize(duration: motion(context), alignment: Alignment.topLeft, child: heading),
            const SizedBox(height: 8),
            const Text('Review permissions and start sharing on the next screen.', style: TextStyle(color: Color(0xffc3dfd9))),
          ]), dark: true),
          const SizedBox(height: 18),
          Row(children: [const Expanded(child: Text('Shortcuts', style: title)),
            TextButton(onPressed: mask == 0 ? null : () => choose(0, preset: true), child: const Text('Clear'))]),
          const SizedBox(height: 6),
          LayoutBuilder(builder: (context, box) {
            final min = MediaQuery.textScalerOf(context).scale(134);
            final cols = ((box.maxWidth + 10) / (min + 10)).floor().clamp(1, 3);
            final width = ((box.maxWidth - 10 * (cols - 1)) / cols).floorToDouble();
            return Wrap(spacing: 10, runSpacing: 10, children: [
              for (final p in presets) if (available & p.$2 == p.$2) tile(p, width)]);
          }),
          group('Capture & control', 0, 4),
          group('Sensors', 4, 9),
          group('Standalone tools', 9, 17),
        ])))));
  }
}
