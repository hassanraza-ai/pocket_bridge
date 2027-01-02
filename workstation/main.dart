import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'core.dart';
import 'dashboard.dart';
import 'style.dart';

final folder = File(Platform.resolvedExecutable).parent.path;
String binary(String name) => '$folder/$name${Platform.isWindows ? ".exe" : ""}';

Future<void> main(List<String> args) async {
  WidgetsFlutterBinding.ensureInitialized();
  final smoke = args.contains('--smoke') || Platform.environment['POCKETBRIDGE_SMOKE'] == '1';
  if (!smoke && args.isNotEmpty && !args.first.startsWith('-psn_')) {
    final result = await Process.start(binary(Platform.isMacOS ? '../Resources/Compatibility/PocketBridge' : 'Compatibility/PocketBridge'), args,
        mode: ProcessStartMode.inheritStdio);
    exit(await result.exitCode);
  }
  try {
    final core = Core.load();
    final host = await Process.start(binary('studio-host'), const []);
    unawaited(host.stderr.drain<void>());
    runApp(Studio(Desktop(core, host, smoke: smoke)));
  } catch (_) {
    runApp(const Studio(Scaffold(body: Center(child: Text(
      'Unable to start PocketBridge. Extract the complete app and reopen it.')))));
  }
}

class Desktop extends StatefulWidget {
  const Desktop(this.core, this.host, {this.smoke = false, super.key});
  final Core core;
  final Process host;
  final bool smoke;
  @override
  State<Desktop> createState() => _DesktopState();
}

class _DesktopState extends State<Desktop> {
  late final session = Session(widget.core);
  final level = ValueNotifier(0.0);
  final preview = ValueNotifier<String?>(null);
  late final StreamSubscription<String> lines;
  Map<String,dynamic> data = {};
  bool stopped = false;
  bool quitting = false;
  String previous = '';

  Future<void> quit() async {
    if (quitting) return;
    quitting = true;
    try {
      widget.host.stdin.writeln('PB1:quit');
      await widget.host.stdin.close();
      await widget.host.exitCode.timeout(const Duration(seconds: 3));
    } catch (_) {
      widget.host.kill();
    }
    exit(0);
  }

  void command(String action) {
    if (action == 'quit') { quit(); return; }
    final parts = action.split('/');
    if (parts.length < 4 || parts[1] != data['revision'].toString() || stopped) return;
    const reviews = ['accept_pair','decline_pair','allow_input','decline_input','receive','decline'];
    final key = parts[2];
    if (!session.request(key == 'stop' ? 13 : reviews.contains(key) ? 14 : 15,
        (data['disconnect'] == true ? 2 : 0) | (data['pending'] == true ? 4 : 0))) return;
    widget.host.stdin.writeln('PB1:$action');
  }

  void lost() {
    if (!mounted || quitting || stopped) return;
    preview.value = null;
    level.value = 0;
    setState(() { stopped = true; data = {}; });
  }

  @override
  void initState() {
    super.initState();
    widget.host.stdin.done.catchError((Object _) { lost(); });
    lines = widget.host.stdout.transform(utf8.decoder).transform(const LineSplitter()).listen((line) {
      if (!mounted || stopped || quitting) return;
      final next = jsonDecode(line) as Map<String,dynamic>;
      session.observe(next['phase']);
      preview.value = next.remove('preview');
      level.value = (next.remove('level') as num).toDouble();
      final stamp = dashboardStamp(widget.core, next);
      if (stamp != previous) {
        previous = stamp;
        setState(() => data = next);
      }
      if (widget.smoke && next['phase'] == 'waiting') {
        WidgetsBinding.instance.addPostFrameCallback((_) => quit());
      }
    }, onDone: lost, onError: (_) => lost());
  }

  @override
  void dispose() {
    lines.cancel();
    widget.host.stdin.close();
    level.dispose();
    preview.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (stopped) {
      return Scaffold(body: Center(child: Column(mainAxisSize: MainAxisSize.min, children: [
        const Text('Receiver stopped. Reopen PocketBridge to reconnect.', style: note),
        FilledButton(onPressed: quit, child: const Text('Quit')),
      ])));
    }
    if (data.isEmpty) return const Scaffold(body: Center(child: CircularProgressIndicator()));
    return Dashboard(widget.core, data, command, level: level, preview: preview);
  }
}
