import 'dart:ffi';
import 'dart:io';

/// Stable scalar ABI. A missing library must never change a device selection.
class Core {
  Core._(DynamicLibrary library)
      : select = library.lookupFunction<Uint32 Function(Uint32, Uint32, Uint32, Uint32),
            int Function(int, int, int, int)>('pb_select'),
        session = library.lookupFunction<Uint32 Function(Uint32, Uint32, Uint32),
            int Function(int, int, int)>('pb_session'),
        stream = library.lookupFunction<Uint32 Function(Uint32, Uint32, Uint32),
            int Function(int, int, int)>('pb_stream') {
    if (library.lookupFunction<Uint32 Function(), int Function()>('pb_abi')() != 1) {
      throw StateError('Incompatible PocketBridge core');
    }
  }

  factory Core.load() {
    final path = Platform.isAndroid ? 'libpocket_core.so' :
        Platform.environment['PB_TEST_CORE'] ?? '${File(Platform.resolvedExecutable).parent.path}/lib/libpocket_core.so';
    return Core._(DynamicLibrary.open(path));
  }

  final int Function(int, int, int, int) select;
  final int Function(int, int, int) stream;
  final int Function(int, int, int) session;
  static const invalid = 0xffffffff;
}

class Session {
  Session(this.core);
  final Core core;
  int state = 0;
  int get phase => state & 255;
  bool get busy => state > 255;
  void observe(String name) {
    final index = ['waiting', 'pair', 'standby', 'live', 'stale', 'busy'].indexOf(name);
    state = core.session(state, index < 0 ? 4 : index, 0);
  }
  bool request(int event, int flags) {
    final next = core.session(state, event, flags);
    if (next == Core.invalid) return false;
    state = next;
    return true;
  }
  void cancel() => state = core.session(state, 17, 0);
}
