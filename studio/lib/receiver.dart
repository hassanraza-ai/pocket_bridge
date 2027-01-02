import 'dart:convert';
import 'package:file_selector/file_selector.dart';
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
    Future<void> choose(String id) async {
      String? value;
      if (id == 'file_send') {
        value = (await openFile())?.path;
      } else if (id == 'receive' && data['textOffer'] != true) {
        value = (await getSaveLocation(suggestedName: 'PocketBridge-file'))?.path;
      } else if (id == 'text_send') {
        var draft = '';
        value = await showDialog<String>(context: context, builder: (context) => AlertDialog(
          title: const Text('Send text to phone'),
          content: TextField(maxLines: 5, autofocus: true, maxLength: 4096, onChanged: (s) => draft = s),
          actions: [
            TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel')),
            FilledButton(onPressed: () {
              if (draft.isNotEmpty && utf8.encode(draft).length <= 4096) Navigator.pop(context, draft);
            }, child: const Text('Send up to 4096 bytes')),
          ]));
      } else {
        dispatch(id);
        return;
      }
      if (value != null && value.isNotEmpty && context.mounted) {
        send('ui/$revision/$id/${base64Encode(utf8.encode(value))}');
      }
    }
    const settings = ['network', 'install-boot', 'disable-boot', 'install', 'protect', 'forget', 'background', 'autostart', 'clear_inputs'];
    const approve = ['accept_pair', 'allow_input', 'extend', 'grant', 'receive'];
    Widget button(String id) {
      final label = Text(buttons[id], textAlign: TextAlign.center);
      final callback = stale && id != 'stop' ? null : () => choose(id);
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
          Center(child: SizedBox.square(dimension: 244, child: _PrivateImage(data['qr'], true))),
        if (data['compare'] != null || (data['manual'] ?? '').isNotEmpty)
          Center(child: Text(data['compare'] ?? data['manual'], style: title)),
        if (preview != null && data['phase'] == 'live')
          RepaintBoundary(child: ValueListenableBuilder<String?>(valueListenable: preview!,
            builder: (context, photo, _) => photo == null ? const SizedBox.shrink() :
              SizedBox(height: 240, child: _PrivateImage(photo, false)))),
        lineOf('readings'), lineOf('extra'), lineOf('transfer'),
        if (data['receivedText'] != null) SelectableText(data['receivedText']),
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
        const Text('Close to minimize. Quit ends the connection.', style: note),
        lineOf('health'), lineOf('notice'),
        ExpansionTile(tilePadding: EdgeInsets.zero, title: const Text('Connection & device settings'),
          children: [
            if (buttons.containsKey('install-boot')) const Text('Camera setup can install kernel headers and v4l2loopback with APT. Linux will ask for administrator approval.', style: note),
            Wrap(spacing: 8, runSpacing: 8, children: [
            for (final id in settings) if (buttons.containsKey(id)) button(id),
          ])]),
      ])));
  }
}

// Keep a single provider for each displayed image. Remove it from Flutter's
// image cache on rotation, stop, disconnect or replacement.
class _PrivateImage extends StatefulWidget {
  const _PrivateImage(this.encoded, this.qr);
  final String encoded;
  final bool qr;

  @override
  State<_PrivateImage> createState() => _PrivateImageState();
}

class _PrivateImageState extends State<_PrivateImage> {
  late MemoryImage provider;
  @override
  void initState() {
    super.initState();
    provider = MemoryImage(base64Decode(widget.encoded));
  }
  @override
  void didUpdateWidget(_PrivateImage old) {
    super.didUpdateWidget(old);
    if (old.encoded != widget.encoded) {
      provider.evict();
      provider = MemoryImage(base64Decode(widget.encoded));
    }
  }
  @override
  void dispose() {
    provider.evict();
    super.dispose();
  }
  @override
  Widget build(BuildContext context) => Image(
    image: provider, fit: BoxFit.contain, gaplessPlayback: !widget.qr,
    filterQuality: widget.qr ? FilterQuality.none : FilterQuality.low,
    semanticLabel: widget.qr ? 'Scan this code from PocketBridge on Android' : 'Camera preview',
    errorBuilder: (_, __, ___) => const Text('Image unavailable. Reconnect to retry.'),
  );
}
