import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/services.dart';
import 'style.dart';

class Controls extends StatefulWidget {
  const Controls(this.mode, this.revision, this.channel, {super.key});
  final String mode;
  final int revision;
  final MethodChannel channel;
  @override
  State<Controls> createState() => _ControlsState();
}

class _ControlsState extends State<Controls> with WidgetsBindingObserver {
  final text = TextEditingController();
  late final Timer hold;
  int mask = 0;
  int? contact;
  bool dragging = false, waiting = false;
  Offset pos = Offset.zero, residue = Offset.zero;
  double pressure = 0, speed = 1.5, wheel = 0, zone = .12;
  String feedback = '';
  Future<bool> send(String op, [Map<String,dynamic> fields = const {}]) async {
    try {
      return await widget.channel.invokeMethod<bool>('control', {
        'op': op, 'mode': widget.mode, 'revision': widget.revision, ...fields,
      }).timeout(const Duration(seconds: 4)) ?? false;
    } on TimeoutException {
      return false;
    } on PlatformException {
      return false;
    }
  }
  void report() {
    if (widget.mode == 'game' || widget.mode == 'tablet') {
      send(widget.mode, {'code': widget.mode == 'game' ? mask : (contact == null ? 0 : 1),
        'x': pos.dx, 'y': pos.dy, 'p': pressure, 'zone': zone});
    }
  }
  void neutral() {
    if (dragging) send('release');
    dragging = false;
    contact = null;
    pos = residue = Offset.zero;
    pressure = 0;
    mask = 0;
    report();
  }
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    hold = Timer.periodic(const Duration(milliseconds: 140), (_) {
      if (dragging) send('renew');
      if (mask != 0 || contact != null) report();
    });
  }
  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state != AppLifecycleState.resumed && mounted) setState(neutral);
  }
  @override
  void dispose() {
    hold.cancel();
    neutral();
    WidgetsBinding.instance.removeObserver(this);
    text.dispose();
    super.dispose();
  }
  Future<void> type(int code) async {
    if (waiting) return;
    final line = text.text;
    if (code == 0 && !RegExp(r'^[ -~]{1,96}$').hasMatch(line)) {
      setState(() => feedback = 'Enter 1–96 printable English keyboard characters.');
      return;
    }
    setState(() { waiting = true; feedback = 'Sending…'; });
    final ok = await send('key', {'code': code, if (code == 0) 'text': line});
    if (!mounted) return;
    setState(() {
      waiting = false;
      if (code == 0 && ok && text.text == line) text.clear();
      feedback = ok ? 'Sent to focused window' : 'Delivery unconfirmed. Check the PC before retrying.';
    });
  }
  Widget keyboard() => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
    TextField(controller: text, maxLength: 96, enableSuggestions: false, autocorrect: false,
      decoration: InputDecoration(labelText: 'Type in the focused PC window',
        suffixIcon: IconButton(tooltip: 'Send text', onPressed: waiting ? null : () => type(0), icon: const Icon(Icons.send)))),
    Text(feedback, style: note),
    Wrap(spacing: 6, children: [
      for (final key in const {4:'Esc',3:'Tab',2:'⌫',1:'Enter',5:'←',7:'↑',8:'↓',6:'→',10:'Home',11:'End',
        12:'PgUp',13:'PgDn',9:'Del',32:'Select all',33:'Copy',35:'Cut',34:'Paste',36:'Undo',37:'Find'}.entries)
        OutlinedButton(onPressed: waiting ? null : () => type(key.key), child: Text(key.value)),
    ]),
  ]);

  void move(Offset delta) {
    final total = residue + delta * speed;
    final whole = Offset(total.dx.roundToDouble(), total.dy.roundToDouble());
    residue = total - whole;
    if (whole != Offset.zero) send('move', {'x': whole.dx, 'y': whole.dy});
  }
  Widget touch() => Column(children: [
    GestureDetector(behavior: HitTestBehavior.opaque, onTap: () => send('click'), onSecondaryTap: () => send('click', {'code':1}),
      onLongPressStart: (_) { dragging = true; send('drag'); },
      onLongPressMoveUpdate: (e) => move(e.localPosition - previous(e.localPosition)),
      onLongPressDown: (e) => previous(e.localPosition),
      onLongPressEnd: (_) => neutral(), onLongPressCancel: () { if (dragging) neutral(); },
      onScaleStart: (_) { wheel = 0; residue = Offset.zero; },
      onScaleUpdate: (e) {
        if (e.pointerCount == 1) { move(e.focalPointDelta); return; }
        wheel += e.focalPointDelta.dy;
        if (wheel.abs() >= 14) { send('scroll', {'code': wheel.sign.toInt()}); wheel = 0; }
      },
      child: Container(height: 215, alignment: Alignment.center,
        decoration: BoxDecoration(color: ink, borderRadius: BorderRadius.circular(24)),
        child: const Text('Tap to click  ·  Hold to drag\nScroll with two fingers', textAlign: TextAlign.center,
          style: TextStyle(color: Colors.white, height: 1.6)))),
    Row(children: [
      for (int i = 0; i < 2; i++) Expanded(child: OutlinedButton(onPressed: () => send('click', {'code':i}),
        child: Text(i == 0 ? 'Left click' : 'Right click'))),
    ]),
    Row(mainAxisAlignment: MainAxisAlignment.spaceEvenly, children: [
      for (final direction in [1, -1]) IconButton(
        tooltip: direction == 1 ? 'Scroll up' : 'Scroll down',
        onPressed: () => send('scroll', {'code':direction}),
        icon: Icon(direction == 1 ? Icons.arrow_upward : Icons.arrow_downward)),
    ]),
    Row(children: [const Text('Speed'), Expanded(child: Slider(value: speed, min: .5, max: 4,
      onChanged: (v) => setState(() => speed = v)))]),
  ]);
  Offset last = Offset.zero;
  Offset previous(Offset value) { final old = last; last = value; return old; }

  Widget surface(bool game) => LayoutBuilder(builder: (context, bounds) {
    final width = bounds.maxWidth;
    final height = game ? 190.0 : 340.0;
    void point(PointerEvent e) {
      if (contact != e.pointer) return;
      final at = e.localPosition;
      setState(() {
        pos = game ? (at - Offset(width/2, height/2)) / 76 :
            Offset((at.dx/width).clamp(0.0,1.0).toDouble(),(at.dy/height).clamp(0.0,1.0).toDouble());
        pressure = e.pressureMax > 0 ? e.pressure/e.pressureMax : 1;
      });
      report();
    }
    void release(PointerEvent e) {
      if (contact != e.pointer) return;
      setState(() { contact = null; pressure = 0; if (game) pos = Offset.zero; });
      report();
    }
    final center = Offset(width/2, height/2);
    final cursor = game ? center + (pos.distance > 1 ? pos/pos.distance : pos) * 76 : Offset(pos.dx*width, pos.dy*height);
    return RawGestureDetector(gestures: {
      EagerGestureRecognizer: GestureRecognizerFactoryWithHandlers<EagerGestureRecognizer>(
        EagerGestureRecognizer.new, (_) {}),
    }, child: Listener(onPointerDown: (e) { contact ??= e.pointer; point(e); }, onPointerMove: point,
      onPointerCancel: release, onPointerUp: release, behavior: HitTestBehavior.opaque,
      child: SizedBox(width: width, height: height, child: Stack(children: [
        Positioned.fill(child: DecoratedBox(decoration: BoxDecoration(color: ink, borderRadius: BorderRadius.circular(22)))),
        if (game) Center(child: Container(height: 154, width: 154,
          decoration: BoxDecoration(shape: BoxShape.circle, border: Border.all(color: mint)))),
        if (game || contact != null) Positioned(left: cursor.dx - 14, top: cursor.dy - 14,
          child: const CircleAvatar(radius: 14, backgroundColor: mint)),
        if (!game && contact == null) const Center(child: Text('Draw with a finger or stylus', style: TextStyle(color: Colors.white))),
      ]))));
  });
  Widget keycap(int bit, String name) {
    void change(bool down) {
      setState(() => mask = down ? mask | bit : mask & ~bit);
      report();
    }
    return Listener(onPointerDown: (_) => change(true), onPointerUp: (_) => change(false),
      onPointerCancel: (_) => change(false), child: Container(alignment: Alignment.center, height: 56, width: 65,
      decoration: BoxDecoration(color: mask & bit == 0 ? ink : teal, borderRadius: BorderRadius.circular(18)),
      child: Text(name, style: const TextStyle(color: Colors.white,fontWeight: FontWeight.bold))));
  }
  @override
  Widget build(BuildContext context) => Padding(padding: const EdgeInsets.all(8), child: Column(children: [
    if (['touch','remote'].contains(widget.mode)) touch(),
    if (['keys','remote'].contains(widget.mode)) keyboard(),
    if (widget.mode == 'tablet') surface(false),
    if (widget.mode == 'game') ...[
      surface(true), const SizedBox(height: 10),
      Wrap(spacing: 8, runSpacing: 8, children: [
        for (final item in const ['A','B','X','Y','LB','RB','LT','RT'].asMap().entries) keycap(1 << item.key, item.value),
      ]),
      Row(children: [const Text('Dead zone'), Expanded(child: Slider(value: zone, max: .4, onChanged: (v) => setState(() => zone = v)))]),
    ],
  ]));
}
