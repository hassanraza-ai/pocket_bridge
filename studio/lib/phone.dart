import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'style.dart';
import 'core.dart';

const phone = MethodChannel('pocketbridge/session');

class Phone extends StatefulWidget {
  const Phone(this.core, this.initial, {super.key});
  final Core core;
  final Map<String, dynamic> initial;
  @override
  State<Phone> createState() => _PhoneState();
}

class _PhoneState extends State<Phone> {
  late final session = Session(widget.core);
  late Map data;
  bool sending = false;
  void accept(Map value) {
    data = value;
    session.observe(data['phase']);
  }

  @override
  void initState() {
    super.initState();
    accept(widget.initial);
    phone.setMethodCallHandler((call) async {
      if (call.method == 'state' && mounted) setState(() => accept(call.arguments as Map));
    });
    WidgetsBinding.instance.addPostFrameCallback((_) => phone.invokeMethod<void>('ready'));
  }

  @override
  void dispose() {
    phone.setMethodCallHandler(null);
    super.dispose();
  }

  Future<void> send(String id) async {
    final event = const {'start': 11, 'pick': 10, 'stop': 12, 'disconnect': 13}[id] ?? 15;
    if (sending || !session.request(event, 3)) return;
    sending = true;
    try {
      final reply = await phone.invokeMapMethod<String, dynamic>('action', {'id': id, 'revision': data['revision']});
      if (mounted && reply != null && reply['revision'] >= data['revision']) setState(() => accept(reply));
    } on PlatformException {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Use native controls to retry.')));
    } finally {
      sending = false;
      session.cancel();
    }
  }

  @override
  Widget build(BuildContext context) {
    final phase = session.phase;
    final actions = data['actions'] as Map;
    Widget action(String id, {bool primary = false}) {
      final item = actions[id];
      if (item == null) return const SizedBox.shrink();
      final text = Text(item['label'], textAlign: TextAlign.center);
      if (item['on'] != null) {
        return SwitchListTile(title: text, value: item['on'], onChanged: (_) => send(id));
      }
      return Padding(padding: const EdgeInsets.symmetric(vertical: 3),
        child: primary ? FilledButton(onPressed: () => send(id), child: text)
          : OutlinedButton(onPressed: () => send(id), child: text));
    }
    final classic = IconButton(tooltip: 'Use native controls', onPressed: () => phone.invokeMethod<void>('classic'),
        icon: const Icon(Icons.open_in_new_rounded));
    if (phase == 3 || phase == 5) {
      return Material(color: canvas, child: ListView(padding: const EdgeInsets.all(8), children: [
        Wrap(spacing: 8, children: [action('stop', primary: true), action('disconnect'), classic]),
        Text(data['status'], style: note),
      ]));
    }
    return Scaffold(
      bottomNavigationBar: phase == 0 ? null : Padding(padding: const EdgeInsets.all(8), child: action('start', primary: true)),
      body: ListView(padding: const EdgeInsets.all(12), children: [
        Row(children: [const Expanded(child: Brand()), classic]),
        const SizedBox(height: 12),
        Panel(Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(phase == 2 ? 'CONNECTED' : phase == 1 ? 'PC FOUND' : 'GET STARTED', style: tag.copyWith(color: mint)),
          const SizedBox(height: 8),
          Text(phase == 2 ? 'Ready to share' : phase == 1 ? 'Review your choices' : 'Link your computer',
            style: title.copyWith(color: Colors.white)),
          const SizedBox(height: 8),
          Text(data['status'], style: note.copyWith(color: Colors.white)),
        ]), dark: true),
        if (phase != 2) ...[action('scan', primary: true), action('manual'), action('remember'), action('biometric')],
        const SizedBox(height: 14),
        Text(data['summary'], style: note),
        action('pick', primary: phase == 2),
        for (final id in ['file', 'front', 'hd', 'document', 'precise']) action(id),
        const Divider(),
        action('background'),
        const Text('Use the ongoing notification to end background sharing.', style: note),
        action('forget'), action('disconnect'),
      ]));
  }
}
