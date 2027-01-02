import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'style.dart';
import 'phone.dart';
import 'core.dart';
import 'picker.dart';
import 'dashboard.dart';

const channel = MethodChannel('pocketbridge/picker/v1');

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final embedded = Platform.isAndroid && WidgetsBinding.instance.platformDispatcher.defaultRouteName == '/session';
  try {
    final core = Core.load();
    if (embedded) {
      runApp(Studio(Phone(core, await phone.invokeMapMethod<String, dynamic>('read') ?? {})));
    } else if (Platform.isAndroid) {
      final data = (await channel.invokeMapMethod<String, dynamic>('read'))!;
      runApp(Studio(Picker(core, data, (mask) => channel.invokeMethod<void>('apply', mask))));
    } else {
      runApp(Studio(Live(core)));
    }
  } catch (_) {
    if (embedded) {
      await phone.invokeMethod<void>('classic');
    } else if (Platform.isAndroid) {
      runApp(Studio(Scaffold(body: Center(child: FilledButton(
        onPressed: () => channel.invokeMethod<void>('cancel'),
        child: const Text('Return to device switches'))))));
    } else {
      exit(1);
    }
  }
}

class Live extends StatefulWidget {
  const Live(this.core, {super.key});
  final Core core;
  @override
  State<Live> createState() => _LiveState();
}

class _LiveState extends State<Live> {
  Map<String, dynamic> data = {};
  final preview = ValueNotifier<String?>(null);
  final level = ValueNotifier<double>(0);
  String previous = '';
  late final StreamSubscription<String> subscription;

  late final session = Session(widget.core);
  void command(String action) {
    if (action.startsWith('ui/')) {
      final parts = action.split('/');
      if (parts.length != 4 || parts[1] != data['revision'].toString()) return;
      final key = parts[2];
      const reviews = ['accept_pair', 'decline_pair', 'allow_input', 'decline_input', 'extend', 'grant', 'receive', 'decline'];
      if (!session.request(key == 'stop' ? 13 : reviews.contains(key) ? 14 : 15,
          (data['disconnect'] == true ? 2 : 0) | (data['pending'] == true ? 4 : 0))) return;
    }
    stdout.writeln('PB1:$action');
  }
  @override
  void initState() {
    super.initState();
    subscription = stdin.transform(utf8.decoder).transform(const LineSplitter()).listen((line) {
      final next = jsonDecode(line) as Map<String, dynamic>;
      if (!mounted) return;
      if (data.isEmpty) command('synced');
      session.observe(next['phase']);
      preview.value = next.remove('preview');
      level.value = (next.remove('level') as num).toDouble();
      final stamp = dashboardStamp(widget.core, next);
      if (stamp != previous) {
        previous = stamp;
        setState(() => data = next);
      }
    }, onDone: () => exit(0));
    WidgetsBinding.instance.addPostFrameCallback((_) => command('ready'));
  }

  @override
  void dispose() {
    subscription.cancel();
    preview.dispose();
    level.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Dashboard(widget.core, data, command, level: level, preview: preview);
}
