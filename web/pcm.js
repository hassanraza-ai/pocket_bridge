class PCM extends AudioWorkletProcessor {
  constructor() {
    super();
    this.block = new DataView(new ArrayBuffer(1920));
    this.offset = 0;
  }
  process(inputs) {
    for (const value of inputs[0][0] || []) {
      this.block.setInt16(this.offset, Math.max(-1, Math.min(1, value)) * 32767, true);
      this.offset += 2;
      if (this.offset === 1920) {
        this.port.postMessage(this.block.buffer);
        this.offset = 0;
      }
    }
    return true;
  }
}
registerProcessor("pcm", PCM);
