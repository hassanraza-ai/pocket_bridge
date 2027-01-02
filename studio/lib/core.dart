import 'dart:ffi';
import 'dart:io';

/// Stable scalar ABI. A missing library must never change a device selection.
class Core {
  Core._(DynamicLibrary library)
      : select = library.lookupFunction<Uint32 Function(Uint32, Uint32, Uint32, Uint32),
            int Function(int, int, int, int)>('pb_select'),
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
  static const invalid = 0xffffffff;
}
