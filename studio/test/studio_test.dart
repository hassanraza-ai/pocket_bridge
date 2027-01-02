import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:pocketbridge/core.dart';
import 'package:pocketbridge/dashboard.dart';
import 'package:pocketbridge/picker.dart';
import 'package:pocketbridge/style.dart';

void main() {
  final core = Core.load();
  test('Rust rejects unavailable devices and stale data', () {
    expect(core.select(1, 2, 1, 0), Core.invalid);
    expect(core.stream(1, 2000, 0), 3);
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
    expect(t.takeException(), isNull);
  });
}
