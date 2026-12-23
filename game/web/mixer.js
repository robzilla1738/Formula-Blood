// Runs the Blood mixer on the audio thread. Also loaded by the page, for browsers without worklets.
class BloodMixer {
  constructor(bytes, rate) {
    const e = this.e = new WebAssembly.Instance(new WebAssembly.Module(bytes), {}).exports;
    if (e.__wasm_call_ctors) e.__wasm_call_ctors();
    this.h = e.vm_audio_open(rate); this.p = e.blood_alloc(384, 16) >>> 0; this.o = e.blood_alloc(32768, 16) >>> 0;
  }
  take(m) {
    const e = this.e;
    if (m.clip) {
      const n = m.clip.length, q = e.blood_alloc(n * 4, 16) >>> 0;
      new Float32Array(e.memory.buffer, q, n).set(m.clip); e.vm_clip(this.h, m.id, q, n); e.blood_free(q, n * 4);
    } else { new Float32Array(e.memory.buffer, this.p, 96).set(m); e.vm_listen(this.h, this.p, 96); }
  }
  render(l, r) {
    const n = l.length; this.e.vm_audio(this.h, this.o, n * 2);
    const s = new Float32Array(this.e.memory.buffer, this.o, n * 2);
    for (let k = 0; k < n; k++) { l[k] = s[k * 2]; r[k] = s[k * 2 + 1]; }
  }
}
if (globalThis.registerProcessor) registerProcessor('blood', class extends AudioWorkletProcessor {
  constructor(o) { super(); this.m = new BloodMixer(o.processorOptions.bytes, sampleRate); this.port.onmessage = (q) => this.m.take(q.data); }
  process(_, out) { const o = out[0]; this.m.render(o[0], o[1] || o[0]); return true; }
});
globalThis.BloodMixer = BloodMixer;
