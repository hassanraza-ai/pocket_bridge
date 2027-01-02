import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:pocketbridge/core.dart';
import 'package:pocketbridge/dashboard.dart';
import 'package:pocketbridge/style.dart';

void main(){
  testWidgets('Desktop selection and consent carry the displayed revision', (t) async {
    final core = Core.load();
    final commands = <String>[];
    for (final width in [460.0, 1150.0]) {
      await t.binding.setSurfaceSize(Size(width, 820));
      await t.pumpWidget(Studio(Dashboard(core, {
        'phase':'pair', 'revision':8, 'headline':'Confirm pairing', 'pending':true,
        'compare':'012345', 'buttons':{'accept_pair':'Numbers match'}, 'options':{},
        'audio':{'on':0}, 'video':{'on':0},
      }, commands.add)));
      await t.pumpAndSettle();
      await t.ensureVisible(find.text('Numbers match'));
      await t.tap(find.text('Numbers match'));
      expect(commands.last, 'ui/8/accept_pair/0');
      expect(t.takeException(), isNull);
    }
    expect(commands.length, 2);
    await t.binding.setSurfaceSize(null);
  });
}
