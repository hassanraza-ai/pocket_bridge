import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter/foundation.dart';
import 'style.dart';

/// Privileged handles remain in the platform host. Every action carries its
/// displayed revision, including actions invoked from a previously opened menu.
class Receiver extends StatelessWidget {
  const Receiver(this.data, this.send, this.preview, {super.key});
  final ValueListenable<String?>? preview;
  final Map<String, dynamic> data;
  final void Function(String) send;

  @override
  Widget build(BuildContext context) {
    final buttons = data['buttons'] as Map;
    final options = data['options'] as Map;
    final revision = data['revision'];
    final stale = data['phase'] == 'stale';
    void dispatch(String id, [int index = 0]) => send('ui/$revision/$id/$index');
    const settings = ['network', 'retry', 'install', 'protect', 'forget', 'background', 'autostart', 'clear_inputs'];
    const approve = ['accept_pair', 'allow_input', 'extend', 'grant', 'receive'];
    Widget button(String id) {
      final label = Text(buttons[id], textAlign: TextAlign.center);
      final callback = stale && id != 'stop' ? null : () => dispatch(id);
      if (approve.contains(id) || id == 'call_button') {
        return FilledButton(onPressed: callback, child: label);
      }
      return OutlinedButton(onPressed: callback, child: label);
    }
    Widget lineOf(String key) => data[key] == null || data[key] == '' ? const SizedBox.shrink()
        : Padding(padding: const EdgeInsets.symmetric(vertical: 5), child: Text(data[key], style: note));
    return Padding(padding: const EdgeInsets.only(top: 14), child: Panel(
      Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text(data['headline'], style: title),
        lineOf('detail'),
        if (data['qr'] != null)
          Center(child: SizedBox.square(dimension: 244, child: Image.memory(base64Decode(data['qr']),
            filterQuality: FilterQuality.none, semanticLabel: 'Scan this code from PocketBridge on Android'))),
        if (data['compare'] != null || (data['manual'] ?? '').isNotEmpty)
          Center(child: Text(data['compare'] ?? data['manual'], style: title)),
        if (preview != null && data['phase'] == 'live')
          RepaintBoundary(child: ValueListenableBuilder<String?>(valueListenable: preview!,
            builder: (context, photo, _) => photo == null ? const SizedBox.shrink() :
              SizedBox(height: 240, child: Image.memory(base64Decode(photo), fit: BoxFit.contain,
                gaplessPlayback: true, semanticLabel: 'Camera preview',
                errorBuilder: (_, __, ___) => const Text('Preview unavailable'))))),
        lineOf('readings'), lineOf('extra'), lineOf('transfer'),
        if (data['progress'] != null) LinearProgressIndicator(value: (data['progress'] as num).toDouble()),
        for (final key in options.keys)
          DropdownButton<int>(isExpanded: true, hint: Text(key == 'screen_size' ? 'Display size' : 'Bluetooth accessory'),
            items: [for (final item in (options[key]['values'] as List).asMap().entries)
              DropdownMenuItem(value: item.key, child: Text(item.value, overflow: TextOverflow.ellipsis))],
            value: options[key]['index'] >= 0 && options[key]['index'] < options[key]['values'].length
                ? options[key]['index'] : null,
            onChanged: stale ? null : (index) { if (index != null) dispatch(key, index); }),
        if (buttons.containsKey('allow_input'))
          const Text('Allow control of this computer until disconnect? Approve only a request you initiated.', style: note),
        const SizedBox(height: 10),
        Wrap(spacing: 10, runSpacing: 8, children: [
          for (final key in buttons.keys) if (!settings.contains(key)) button(key),
        ]),
        lineOf('health'), lineOf('notice'),
        ExpansionTile(tilePadding: EdgeInsets.zero, title: const Text('Connection & device settings'),
          children: [Wrap(spacing: 8, runSpacing: 8, children: [
            for (final id in settings) if (buttons.containsKey(id)) button(id),
          ])]),
      ])));
  }
}
