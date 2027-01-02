import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'core.dart';
import 'receiver.dart';
import 'style.dart';

int streamState(Core core, Map d) =>
    core.stream(d['on'] ?? 0, d['age'] ?? Core.invalid, d['failed'] ?? 0);

// A new age in milliseconds alone should not rebuild the dashboard.
String dashboardStamp(Core core, Map<String, dynamic> data) => jsonEncode({
  ...data,
  for (final name in ['video', 'audio'])
    name: [streamState(core, data[name]), data[name]['rate'], data[name]['drops']],
});

class Dashboard extends StatelessWidget {
  const Dashboard(this.core, this.data, this.command, {this.level, this.preview, super.key});
  final ValueListenable<double>? level;
  final ValueListenable<String?>? preview;
  final Core core;
  final Map<String, dynamic> data;
  final void Function(String) command;

  Widget device(BuildContext context, bool video) {
    final name = video ? 'video' : 'audio';
    final d = data[name] as Map? ?? const {};
    final status = streamState(core, d);
    final caption = ['Off', 'Starting', 'Receiving', 'No recent data', 'Check device'][status];
    final color = status >= 3 ? const Color(0xffac4500) : (status == 2 ? teal : muted);
    return Panel(Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Wrap(spacing: 10, crossAxisAlignment: WrapCrossAlignment.center, children: [
        Icon(video ? Icons.videocam_outlined : Icons.mic_none_rounded, color: teal),
        Text(video ? 'Camera' : 'Microphone', style: title.copyWith(fontSize: 19)),
      ]),
      const SizedBox(height: 18),
      Wrap(spacing: 9, crossAxisAlignment: WrapCrossAlignment.center, children: [
        Text(status == 2 && d['rate'] != null ? "${d['rate']}" : '—', style: title.copyWith(fontSize: 29)),
        Text(video ? 'fps' : 'blocks/s', style: note),
        Text(caption, style: TextStyle(color: color, fontWeight: FontWeight.w600)),
      ]),
      const SizedBox(height: 14),
      if (video)
        Text("Dropped frames  ·  ${d['drops'] ?? 0}", style: note)
      else
        SizedBox(height: 20, child: Center(child: RepaintBoundary(child:
          level == null ? const LinearProgressIndicator(value: 0) :
          ValueListenableBuilder<double>(valueListenable: level!, builder: (context, peak, child) =>
          TweenAnimationBuilder<double>(duration: motion(context),
            tween: Tween(end: status == 2 ? peak : 0.0),
            builder: (_, value, __) => LinearProgressIndicator(value: value, minHeight: 8,
              backgroundColor: line, borderRadius: BorderRadius.circular(10), semanticsLabel: 'Microphone activity')))))),
    ]));
  }

  @override
  Widget build(BuildContext context) => LayoutBuilder(
      builder: (context, bounds) => content(context, bounds.maxWidth));

  Widget content(BuildContext context, double width) {
    final phase = data['phase'] ?? 'starting';
    final pending = data['pending'] == true;
    final live = phase == 'live';
    final connected = live || phase == 'standby';
    final (headline, hint, action) = pending
        ? ('Review a request', 'Check the request on this computer before allowing access.', 'Review request')
        : switch (phase) {
          'waiting' => ('Connect your phone', 'Plug in a USB cable and enable USB tethering on Android. Your internet connection can stay on.', 'Connection options'),
          'pair' => ('Pair your phone', 'Scan the code below using PocketBridge on Android.', 'Show pairing code'),
          'standby' => ('Ready to share', 'Choose your next tool on your phone. This session is still connected.', 'Manage session'),
          'live' => ('Sharing is active', 'Manage active devices, check signal and review access below.', 'Live controls'),
          'stale' => ('Checking connection', 'The receiver has stopped reporting. Open it to check the connection.', 'Check receiver'),
          _ => ('Starting receiver', 'Checking your devices and network connection…', 'Open controls'),
        };
    final wide = width >= 700 && MediaQuery.textScalerOf(context).scale(16) <= 23;
    final managed = data['buttons'] != null;
    final hero = Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text(data['lan'] == true ? 'LOCAL NETWORK' : 'USB TETHERING', style: tag.copyWith(color: mint)),
      const SizedBox(height: 13),
      AnimatedSwitcher(duration: motion(context),
        child: Text(headline, key: ValueKey(headline), style: title.copyWith(fontSize: wide ? 32 : 25, color: Colors.white))),
      const SizedBox(height: 8),
      Text(hint, style: note.copyWith(color: const Color(0xffc3dfd9))),
      const SizedBox(height: 22),
      FilledButton(style: FilledButton.styleFrom(backgroundColor: mint, foregroundColor: ink,
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 15)),
        onPressed: () => command('show'), child: Text(managed ? 'Open native controls' : action, textAlign: TextAlign.center)),
    ]);
    return Scaffold(body: SafeArea(child: Align(alignment: Alignment.topCenter, child:
      ConstrainedBox(constraints: const BoxConstraints(maxWidth: 1030), child: ListView(
        padding: EdgeInsets.all(wide ? 30 : 16), children: [
          Wrap(alignment: WrapAlignment.spaceBetween, crossAxisAlignment: WrapCrossAlignment.center, children: [
            const Brand(),
            if (wide) TextButton(onPressed: () => command('show'), child: const Text('Open receiver')),
            IconButton(tooltip: 'Device setup', icon: const Icon(Icons.settings_outlined),
              onPressed: () => command(managed ? 'show' : 'setup')),
          ]),
          const SizedBox(height: 21),
          Panel(!wide ? hero : Row(children: [
            Expanded(child: hero),
            Padding(padding: const EdgeInsets.only(left: 28, right: 12), child:
              RepaintBoundary(child: CustomPaint(size: const Size(172, 146), painter: LinkDiagram(connected)))),
          ]), pad: wide ? 30 : 20, dark: true),
          if (managed) Receiver(data, command, preview),
          const SizedBox(height: 24),
          Wrap(spacing: 14, crossAxisAlignment: WrapCrossAlignment.center, children: [
            const Text('Device activity', style: title),
            if (data['input'] != null) Chip(label: Text(data['input'])),
          ]),
          const SizedBox(height: 12),
          if (wide)
            Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Expanded(child: device(context, true)), const SizedBox(width: 14), Expanded(child: device(context, false)),
            ])
          else ...[device(context, true), const SizedBox(height: 12), device(context, false)],
          const SizedBox(height: 17),
          if (!managed) Wrap(spacing: 18, runSpacing: 8, crossAxisAlignment: WrapCrossAlignment.center, children: [
            FilledButton(onPressed: data['test'] == true ? () => command('call') : null,
              child: Text(data['testing'] == true ? 'Cancel test' : 'Test my call')),
            if (data['disconnect'] == true)
              TextButton(onPressed: () => command('disconnect'), child: const Text('Disconnect'))
            else if (!connected) const Text('Share camera and microphone to test a call.', style: note),
          ]),
        ])))));
  }
}

class LinkDiagram extends CustomPainter {
  LinkDiagram(this.connected);
  final bool connected;
  @override
  void paint(Canvas c, Size size) {
    final pen = Paint()..style = PaintingStyle.stroke..strokeCap = StrokeCap.round..strokeWidth = 3..color = mint;
    c.drawCircle(const Offset(86, 73), 70, Paint()..color = const Color(0x1280f2c9));
    c.drawRRect(RRect.fromLTRBR(59, 24, 165, 94, const Radius.circular(8)), pen);
    c.drawLine(const Offset(54, 101), const Offset(170, 101), pen);
    c.drawRRect(RRect.fromLTRBR(4, 37, 42, 111, const Radius.circular(7)), pen);
    c.drawLine(const Offset(19, 103), const Offset(27, 103), pen);
    if (!connected) pen.color = const Color(0xff7ca1a2);
    c.drawPath(Path()..moveTo(23, 112)..quadraticBezierTo(23, 131, 45, 131)..lineTo(95, 131)
      ..quadraticBezierTo(113, 131, 113, 103), pen);
    pen.color = mint;
    if (connected) {
      c.drawPath(Path()..moveTo(99, 59)..lineTo(109, 68)..lineTo(126, 48), pen);
    } else {
      for (final x in [100.0, 112.0, 124.0]) { c.drawCircle(Offset(x, 59), 1, pen); }
    }
  }

  @override
  bool shouldRepaint(LinkDiagram old) => old.connected != connected;
}
