import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:pocketbridge/core.dart';
import 'package:pocketbridge/controls.dart';
import 'package:pocketbridge/phone.dart';
import 'package:pocketbridge/dashboard.dart';
import 'package:pocketbridge/picker.dart';
import 'package:pocketbridge/style.dart';

void main() {
  final core = Core.load();
  testWidgets('Flutter releases held buttons and pen and transmits only explicitly sent text', (t) async {
    final events = <Map>[];
    final channel = TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
    channel.setMockMethodCallHandler(phone, (call) async {
      events.add(call.arguments as Map);
      return true;
    });
    addTearDown(() => channel.setMockMethodCallHandler(phone, null));
    Future<void> show(String mode) => t.pumpWidget(Studio(Scaffold(body: SingleChildScrollView(
      child: Controls(mode, 19, phone, key: ValueKey(mode))))));
    await show('game');
    final finger = await t.startGesture(t.getCenter(find.text('A')));
    await t.pump(const Duration(milliseconds: 160));
    expect(events.last['code'], 1);
    await finger.up();
    await t.pump();
    expect(events.last['code'], 0);
    await show('tablet');
    final pen = await t.startGesture(t.getCenter(find.text('Draw with a finger or stylus')));
    await pen.moveBy(const Offset(0, 70));
    await t.pump();
    expect(events.last['code'], 1);
    await pen.cancel();
    await t.pump();
    expect(events.last['code'], 0);
    await show('remote');
    await t.enterText(find.byType(TextField), 'Testing');
    expect(events.last['op'], isNot('key'));
    await t.tap(find.byTooltip('Send text'));
    await t.pump();
    expect(events.last['text'], 'Testing');
    expect(events.every((event) => event['revision'] == 19), isTrue);
    await t.pumpWidget(const SizedBox());
  });

  test('Rust rejects unavailable devices and stale data', () {
    expect(core.select(1, 2, 1, 0), Core.invalid);
    expect(core.stream(1, 2000, 0), 3);
  });

  test('only visible stream changes rebuild the dashboard', () {
    String stamp(int age) => dashboardStamp(core, {
      'phase': 'live', 'video': {'on': 1, 'age': age, 'rate': 30}, 'audio': {'on': 0},
    });
    expect(stamp(10), stamp(1910));
    expect(stamp(1999), isNot(stamp(2000)));
  });

  testWidgets('large text and restricted devices', (t) async {
    await t.binding.setSurfaceSize(const Size(320, 700));
    addTearDown(() => t.binding.setSurfaceSize(null));
    await t.pumpWidget(Studio(MediaQuery(
      data: const MediaQueryData(size: Size(320, 700), textScaler: TextScaler.linear(1.8), disableAnimations: true),
      child: Picker(core, {'mask': 2, 'available': 3}, (_) async {}))));
    final list = find.byType(Scrollable).first;
    await t.scrollUntilVisible(find.text('Mic only'), 130, scrollable: list);
    expect(find.text('Mic only'), findsOneWidget);
    expect(find.text('Video call'), findsOneWidget);
    expect(find.text('Mic + controls'), findsNothing);
    await t.scrollUntilVisible(find.text('Clear'), -90, scrollable: list);
    await t.ensureVisible(find.text('Clear'));
    await t.tap(find.text('Clear'));
    await t.pumpAndSettle();
    expect(find.text('Apply selection (0)'), findsOneWidget);
  });

  testWidgets('Linux approval carries displayed revision', (t) async {
    final sent = <String>[];
    await t.pumpWidget(Studio(Dashboard(core, {
      'phase': 'pair', 'headline': 'Pair this phone?', 'compare': '012345',
      'revision': 17, 'pending': true, 'buttons': {'accept_pair': 'Numbers match'}, 'options': {},
    }, sent.add)));
    expect(find.text('012345'), findsOneWidget);
    await t.ensureVisible(find.text('Numbers match'));
    await t.tap(find.text('Numbers match'));
    expect(sent, ['ui/17/accept_pair/0']);
  });

  testWidgets('phone live commands carry revision and stop stays separate', (t) async {
    final channel = t.binding.defaultBinaryMessenger;
    final sent = <String>[];
    final initial = <String, dynamic>{
      'revision': 7, 'phase': 'live', 'status': 'Ready',
      'panel': {'mode': 'Slide remote', 'lines': [], 'volume': -1, 'editor': false},
      'actions': {
        'tool0': {'label': 'Next slide'}, 'stop': {'label': 'Stop sharing'},
        'disconnect': {'label': 'Disconnect'}
      },
    };
    channel.setMockMethodCallHandler(phone, (call) async {
      if (call.method == 'action') {
        final args = call.arguments as Map;
        expect(args['revision'], 7);
        sent.add(args['id']);
        return initial;
      }
      return null;
    });
    addTearDown(() => channel.setMockMethodCallHandler(phone, null));
    await t.pumpWidget(Studio(Phone(core, initial)));
    for (final label in ['Next slide', 'Stop sharing', 'Disconnect']) {
      await t.tap(find.text(label));
      await t.pumpAndSettle();
    }
    expect(sent, ['tool0', 'stop', 'disconnect']);
  });

  testWidgets('picker applies only explicit choices', (t) async {
    await t.binding.setSurfaceSize(const Size(360, 780));
    addTearDown(() => t.binding.setSurfaceSize(null));
    int? result;
    await t.pumpWidget(Studio(Picker(core, {'mask': 0, 'available': 131071}, (bits) async {result = bits;})));
    await t.tap(find.text('Mic + controls'));
    await t.pumpAndSettle();
    expect(find.text('Apply selection (3)'), findsOneWidget);
    expect(result, isNull);
    await t.tap(find.text('Drawing tablet').first);
    await t.pumpAndSettle();
    await t.tap(find.text('Apply selection (1)'));
    expect(result, 2048);
  });

  testWidgets('dashboard scales and exposes only explicit actions', (t) async {
    await t.binding.setSurfaceSize(const Size(940, 720));
    addTearDown(() => t.binding.setSurfaceSize(null));
    final commands = <String>[];
    await t.pumpWidget(Studio(Dashboard(core, {'phase': 'live', 'pending': true,
      'video': {'on': 1, 'age': 33, 'rate': 30}, 'audio': {'on': 1, 'age': 2001}}, commands.add)));
    await t.pumpAndSettle();
    expect(find.text('30'), findsOneWidget);
    expect(find.text('No recent data'), findsOneWidget);
    await t.tap(find.text('Review request'));
    expect(commands, ['show']);
    await t.binding.setSurfaceSize(const Size(340, 680));
    await t.pumpAndSettle();
  });
}
