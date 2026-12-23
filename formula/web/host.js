// The whole browser side of FORMULA BLOOD. It holds no game logic: it forwards input to the Blood module,
// replays the GPU command words Blood writes, and hands Blood's samples to the speakers.
(async () => {
  const canvas = document.getElementById('c');
  const gl = canvas.getContext('webgl2', { antialias: false, alpha: false, powerPreference: 'high-performance', preserveDrawingBuffer: !!window.VM_KEEP });
  const fail = (m) => { document.getElementById('msg').textContent = m; throw Error(m); };
  if (!gl) fail('This game needs WebGL2, which this browser does not offer.');
  const hdr = gl.getExtension('EXT_color_buffer_float') || gl.getExtension('EXT_color_buffer_half_float');
  if (!hdr) fail('This device cannot render HDR targets.');
  gl.getExtension('OES_texture_float_linear');
  const aniso = gl.getExtension('EXT_texture_filter_anisotropic');

  const bytes = await window.VM_WASM();
  const module = await WebAssembly.compile(bytes);
  const e = (await WebAssembly.instantiate(module, {})).exports;
  if (e.__wasm_call_ctors) e.__wasm_call_ctors();
  const q = new URLSearchParams(location.search);
  const touch = q.has('touch') || (matchMedia('(pointer: coarse)').matches && navigator.maxTouchPoints > 0);

  // ── input: a flat array of floats Blood reads every frame ──
  const N_IN = 64, inPtr = e.blood_alloc(N_IN * 4, 16) >>> 0;
  const keys = new Set(), pressed = new Set(), touches = new Map();
  let mdx = 0, mdy = 0, buttons = 0, wheel = 0, gamepad = [0, 0, 0, 0, 0, 0, 0];
  const CODES = ['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ArrowUp', 'ArrowLeft', 'ArrowDown', 'ArrowRight', 'Space', 'ShiftLeft', 'KeyF', 'KeyE', 'KeyC', 'KeyR', 'KeyT', 'KeyH', 'KeyM', 'Enter', 'Escape', 'KeyQ', 'KeyP'];
  addEventListener('keydown', (ev) => { if (CODES.includes(ev.code)) { ev.preventDefault(); if (!ev.repeat) { keys.add(ev.code); pressed.add(ev.code); } wake(); } });
  addEventListener('keyup', (ev) => keys.delete(ev.code));
  addEventListener('blur', () => { keys.clear(); buttons = 0; });
  // Mouse presses travel the same path as touches.
  let clicks = 0;
  canvas.addEventListener('mousedown', (ev) => { buttons |= 1 << ev.button; wake(); if (ev.button === 0) touches.set('m', [ev.clientX / innerWidth, ev.clientY / innerHeight, 500 + clicks++ % 400]); });
  addEventListener('mouseup', (ev) => { buttons &= ~(1 << ev.button); if (ev.button === 0) release('m'); });
  addEventListener('mousemove', (ev) => { mdx += ev.movementX; mdy += ev.movementY; const t = touches.get('m'); if (t) { t[0] = ev.clientX / innerWidth; t[1] = ev.clientY / innerHeight; } });
  canvas.addEventListener('wheel', (ev) => { wheel += ev.deltaY; ev.preventDefault(); }, { passive: false });
  canvas.addEventListener('contextmenu', (ev) => ev.preventDefault());
  // A press shorter than one frame still has to reach Blood once.
  const ended = new Set(), release = (id) => { if (touches.has(id)) ended.add(id); };
  const onTouch = (ev) => {
    ev.preventDefault(); wake();
    for (const t of ev.changedTouches) {
      if (ev.type === 'touchend' || ev.type === 'touchcancel') release(t.identifier);
      else { ended.delete(t.identifier); touches.set(t.identifier, [t.clientX / innerWidth, t.clientY / innerHeight, (t.identifier >>> 0) % 499]); }
    }
  };
  for (const n of ['touchstart', 'touchmove', 'touchend', 'touchcancel']) canvas.addEventListener(n, onTouch, { passive: false });

  // ── GPU replay ──
  const P = [], T = [], TK = [], TF = [], FB = [], B = [], V = [];
  const kind = [gl.TEXTURE_2D, gl.TEXTURE_2D_ARRAY, gl.TEXTURE_3D, gl.TEXTURE_CUBE_MAP];
  const fmts = [
    [gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE], [gl.SRGB8_ALPHA8, gl.RGBA, gl.UNSIGNED_BYTE], [gl.RGBA16F, gl.RGBA, gl.HALF_FLOAT],
    [gl.R11F_G11F_B10F, gl.RGB, gl.FLOAT], [gl.DEPTH_COMPONENT24, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT], [gl.RGBA32F, gl.RGBA, gl.FLOAT],
    [gl.R8, gl.RED, gl.UNSIGNED_BYTE], [gl.DEPTH_COMPONENT24, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT]];
  const attrT = [gl.FLOAT, gl.UNSIGNED_BYTE, gl.BYTE], bufT = [gl.ARRAY_BUFFER, gl.ELEMENT_ARRAY_BUFFER, gl.UNIFORM_BUFFER];
  const none = gl.createVertexArray(), dec = new TextDecoder(), dArr = new Float32Array(32);
  let cur = null, dLo = 32, dHi = 0;
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
  const shader = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); return o; };
  const check = (p) => {
    p.ok = true;
    if (!gl.getProgramParameter(p.o, gl.LINK_STATUS)) {
      const log = [gl.getShaderInfoLog(p.v), gl.getShaderInfoLog(p.f), gl.getProgramInfoLog(p.o)].join('\n');
      console.error('program ' + p.id + '\n' + log); fail('Shader ' + p.id + ' failed: ' + log.slice(0, 400));
    }
    gl.useProgram(p.o);
    for (const [i, n] of ['Frame', 'View'].entries()) { const b = gl.getUniformBlockIndex(p.o, n); if (b !== gl.INVALID_INDEX) gl.uniformBlockBinding(p.o, b, i); }
    for (let i = 0; i < 16; i++) { const l = gl.getUniformLocation(p.o, 's' + i); if (l) gl.uniform1i(l, i); }
    p.d = gl.getUniformLocation(p.o, 'D');
  };
  const flush = () => { if (cur && cur.d && dHi > 0) { gl.uniform4fv(cur.d, dArr, 0, 32); dHi = 0; } };
  function run(w, f, n) {
    let i = 0;
    const text = () => { const len = w[i++], s = dec.decode(new Uint8Array(w.buffer, w.byteOffset + i * 4, len).slice()); i += (len + 3) >> 2; return s; };
    while (i < n) {
      switch (w[i++]) {
        case 1: {
          const id = w[i++], d = text(), v = text(), fr = text(), head = '#version 300 es\nprecision highp float;precision highp int;precision highp sampler3D;precision highp sampler2DArray;precision highp sampler2DArrayShadow;\n';
          const p = { id, o: gl.createProgram(), v: shader(gl.VERTEX_SHADER, head + d + v), f: shader(gl.FRAGMENT_SHADER, head + d + fr) };
          gl.attachShader(p.o, p.v); gl.attachShader(p.o, p.f); gl.linkProgram(p.o); P[id] = p; break;
        }
        case 2: {
          const [id, k, fm, W, H, D, lv, fl] = w.subarray(i, i += 8), t = kind[k];
          if (T[id]) gl.deleteTexture(T[id]);
          T[id] = gl.createTexture(); TK[id] = t; TF[id] = fmts[fm]; gl.bindTexture(t, T[id]);
          const levels = lv || (Math.log2(Math.max(W, H)) | 0) + 1;
          if (k === 1 || k === 2) gl.texStorage3D(t, levels, fmts[fm][0], W, H, D); else gl.texStorage2D(t, levels, fmts[fm][0], W, H);
          gl.texParameteri(t, gl.TEXTURE_MAG_FILTER, fl & 1 ? gl.LINEAR : gl.NEAREST);
          gl.texParameteri(t, gl.TEXTURE_MIN_FILTER, fl & 2 ? gl.LINEAR_MIPMAP_LINEAR : fl & 1 ? gl.LINEAR : gl.NEAREST);
          for (const x of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T, gl.TEXTURE_WRAP_R]) gl.texParameteri(t, x, fl & 4 ? gl.REPEAT : gl.CLAMP_TO_EDGE);
          if (fm === 7) { gl.texParameteri(t, gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE); gl.texParameteri(t, gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL); }
          if (aniso && fl & 4) gl.texParameterf(t, aniso.TEXTURE_MAX_ANISOTROPY_EXT, touch ? 4 : 16);
          break;
        }
        case 3: {
          const [id, W, H, z, D, c] = w.subarray(i, i += 6), F = TF[id], t = TK[id];
          const src = F[2] === gl.FLOAT ? f.subarray(i, i + c) : new Uint8Array(w.buffer, w.byteOffset + i * 4, c * 4); i += c;
          gl.bindTexture(t, T[id]);
          if (t === gl.TEXTURE_2D) gl.texSubImage2D(t, 0, 0, z, W, H, F[1], F[2], src); else gl.texSubImage3D(t, 0, 0, 0, z, W, H, D, F[1], F[2], src);
          break;
        }
        case 4: { const id = w[i++]; gl.bindTexture(TK[id], T[id]); gl.generateMipmap(TK[id]); break; }
        case 5: {
          const [id, c, l, d, dl, ms, W, H] = w.subarray(i, i += 8);
          if (FB[id]) { gl.deleteFramebuffer(FB[id].o); for (const r of FB[id].r) gl.deleteRenderbuffer(r); }
          const fb = FB[id] = { o: gl.createFramebuffer(), r: [] }; gl.bindFramebuffer(gl.FRAMEBUFFER, fb.o);
          if (ms > 1) {
            const s = Math.min(ms, gl.getInternalformatParameter(gl.RENDERBUFFER, gl.RGBA16F, gl.SAMPLES)[0] || 1);
            for (const [a, fm] of [[gl.COLOR_ATTACHMENT0, gl.RGBA16F], [gl.DEPTH_ATTACHMENT, gl.DEPTH_COMPONENT24]]) {
              const r = gl.createRenderbuffer(); fb.r.push(r); gl.bindRenderbuffer(gl.RENDERBUFFER, r);
              gl.renderbufferStorageMultisample(gl.RENDERBUFFER, s, fm, W, H); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, a, gl.RENDERBUFFER, r);
            }
          } else {
            const at = (p, x, y) => { if (!x) return; const t = TK[x]; if (t === gl.TEXTURE_2D) gl.framebufferTexture2D(gl.FRAMEBUFFER, p, t, T[x], 0); else if (t === gl.TEXTURE_CUBE_MAP) gl.framebufferTexture2D(gl.FRAMEBUFFER, p, gl.TEXTURE_CUBE_MAP_POSITIVE_X + y, T[x], 0); else gl.framebufferTextureLayer(gl.FRAMEBUFFER, p, T[x], 0, y); };
            at(gl.COLOR_ATTACHMENT0, c, l); at(gl.DEPTH_ATTACHMENT, d, dl);
            if (!c) { gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE); }
          }
          const st = gl.checkFramebufferStatus(gl.FRAMEBUFFER); if (st !== gl.FRAMEBUFFER_COMPLETE) console.error('target', id, st.toString(16));
          break;
        }
        case 6: { const id = w[i++], W = w[i++], H = w[i++]; gl.bindFramebuffer(gl.FRAMEBUFFER, id ? FB[id].o : null); gl.viewport(0, 0, W, H); break; }
        case 7: { const m = w[i++]; gl.depthMask(true); gl.colorMask(true, true, true, true); st = -1; gl.clearColor(0, 0, 0, 0); gl.clear((m & 1 ? gl.COLOR_BUFFER_BIT : 0) | (m & 2 ? gl.DEPTH_BUFFER_BIT : 0)); break; }
        case 8: {
          const [s, d, W, H] = w.subarray(i, i += 4);
          gl.bindFramebuffer(gl.READ_FRAMEBUFFER, FB[s].o); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, FB[d].o);
          gl.blitFramebuffer(0, 0, W, H, 0, 0, W, H, gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT, gl.NEAREST);
          gl.invalidateFramebuffer(gl.READ_FRAMEBUFFER, [gl.COLOR_ATTACHMENT0, gl.DEPTH_ATTACHMENT]); break;
        }
        case 9: {
          const id = w[i++], k = bufT[w[i++]], c = w[i++], had = B[id]; gl.bindVertexArray(null);
          if (!had) B[id] = gl.createBuffer(); gl.bindBuffer(k, B[id]); gl.bufferData(k, w.subarray(i, i + c), had ? gl.DYNAMIC_DRAW : gl.STATIC_DRAW); i += c; break;
        }
        case 10: {
          const id = w[i++], vb = w[i++], ib = w[i++], sd = w[i++], c = w[i++];
          if (V[id]) gl.deleteVertexArray(V[id]); V[id] = gl.createVertexArray(); gl.bindVertexArray(V[id]); gl.bindBuffer(gl.ARRAY_BUFFER, B[vb]); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, B[ib]);
          for (let a = 0; a < c; a++, i += 5) { gl.enableVertexAttribArray(w[i]); gl.vertexAttribPointer(w[i], w[i + 1], attrT[w[i + 2]], !!w[i + 3], sd, w[i + 4]); }
          gl.bindVertexArray(null); break;
        }
        case 11: { cur = P[w[i++]]; if (!cur.ok) check(cur); gl.useProgram(cur.o); dHi = 32; break; }
        case 12: { gl.activeTexture(gl.TEXTURE0 + w[i++]); const id = w[i++]; if (T[id]) gl.bindTexture(TK[id], T[id]); break; }
        case 13: { const s = w[i++]; gl.bindBufferBase(gl.UNIFORM_BUFFER, s, B[w[i++]]); break; }
        case 14: {
          const s = w[i++]; if (s === st) break; st = s; const on = (c, b) => s & b ? gl.enable(c) : gl.disable(c);
          on(gl.DEPTH_TEST, 1); gl.depthMask(!!(s & 2)); on(gl.CULL_FACE, 4); gl.cullFace(s & 32 ? gl.FRONT : gl.BACK);
          if (s & 24) { gl.enable(gl.BLEND); s & 16 ? gl.blendFunc(gl.ONE, gl.ONE) : gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); } else gl.disable(gl.BLEND);
          on(gl.POLYGON_OFFSET_FILL, 64); if (s & 64) gl.polygonOffset(2, 3); gl.depthFunc(s & 128 ? gl.LEQUAL : gl.LESS); const c = !(s & 256); gl.colorMask(c, c, c, c); break;
        }
        case 15: { const s = w[i++] * 4; for (let k = 0; k < 4; k++) dArr[s + k] = f[i++]; dHi = 32; break; }
        case 16: { flush(); gl.bindVertexArray(V[w[i]]); gl.drawElementsInstanced(gl.TRIANGLES, w[i + 2], gl.UNSIGNED_INT, w[i + 1] * 4, w[i + 3]); i += 4; break; }
        case 17: { flush(); gl.bindVertexArray(none); gl.drawArraysInstanced(gl.TRIANGLES, 0, w[i], w[i + 1]); i += 2; break; }
        default: fail('bad GPU command ' + w[i - 1] + ' at ' + (i - 1) + '/' + n);
      }
    }
  }
  let st = -1;

  // ── sound: a second copy of the Blood module mixes on the audio thread ──
  // Recordings are fetched up front and decoded on the first press, which is when browsers allow sound.
  let audio = null;
  const quiet = q.has('mute'), get = async (f) => { const r = await fetch(f); if (!r.ok) throw Error(f + ' ' + r.status); return r.arrayBuffer(); };
  const index = quiet ? null : get('audio/index.json').then((b) => JSON.parse(new TextDecoder().decode(b)));
  // All the clips arrive as one file, cut up by the sizes in the index.
  const files = index && Promise.all([index, get('audio/clips.bin')]).then(([x, b]) => { let at = 0; return x.sizes.map((n) => b.slice(at, at += n)); });
  if (files) files.catch(() => {});
  async function startAudio() {
    if (audio || quiet) return; audio = { state: 'starting' };
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)({ latencyHint: 'interactive' }); audio.ctx = ctx; ctx.resume();
      const opt = { outputChannelCount: [2], numberOfInputs: 0, processorOptions: { bytes: bytes.slice(0) } };
      let post, node;
      for (const src of ['mixer.js', null]) {
        if (node || !ctx.audioWorklet) break;
        try {
          await ctx.audioWorklet.addModule(src || URL.createObjectURL(new Blob([await get('mixer.js')], { type: 'text/javascript' })));
          node = new AudioWorkletNode(ctx, 'blood', opt); post = (m, t) => node.port.postMessage(m, t || []); audio.path = src ? 'worklet' : 'blob worklet';
        } catch (err) { console.warn('worklet:', err.message); }
      }
      if (!node) {
        const m = new BloodMixer(bytes, ctx.sampleRate); node = ctx.createScriptProcessor(2048, 0, 2);
        node.onaudioprocess = (ev) => m.render(ev.outputBuffer.getChannelData(0), ev.outputBuffer.getChannelData(1)); post = (x) => m.take(x); audio.path = 'page';
      }
      node.connect(ctx.destination); audio.node = node; audio.post = post;
      audio.low = ctx.createBiquadFilter(); audio.low.type = 'lowpass'; audio.low.frequency.value = 20000; audio.low.connect(ctx.destination);
      audio.songs = (await index).music; audio.on = 0; audio.track = {};
      const list = await files; let next = 0; audio.loaded = 0;
      const work = async () => {
        while (next < list.length) {
          const id = next++, raw = await list[id]; if (!raw) continue;
          const pcm = (await ctx.decodeAudioData(raw)).getChannelData(0).slice(); post({ id, clip: pcm }, [pcm.buffer]); audio.loaded++;
        }
      };
      await Promise.all([work(), work(), work(), work()]); audio.state = 'ready';
    } catch (err) { console.warn('no sound:', err.message); audio.state = err.message; }
  }
  // Blood names the track and its level; the page streams the file and crossfades.
  function music(song, level, cut) {
    const a = audio, now = a.ctx.currentTime;
    a.low.frequency.setTargetAtTime(cut, now, 0.12);
    if (song && !a.track[song]) {
      const t = a.track[song] = { gain: a.ctx.createGain() }; t.gain.gain.value = 0; t.gain.connect(a.low);
      get(`audio/music_${a.songs[song - 1]}.mp3`).then((b) => {
        t.el = new Audio(URL.createObjectURL(new Blob([b], { type: 'audio/mpeg' }))); t.el.loop = true;
        a.ctx.createMediaElementSource(t.el).connect(t.gain); if (a.on === song) t.el.play().catch(() => {});
      }).catch((err) => console.warn('music:', err.message));
    }
    if (a.on !== song) {
      const old = a.track[a.on]; a.on = song; if (old) old.quit = performance.now() + 1800;
      const t = a.track[song]; if (t) { t.quit = 0; if (t.el) { t.el.currentTime = 0; t.el.play().catch(() => {}); } }
    }
    for (const [k, t] of Object.entries(a.track)) {
      t.gain.gain.setTargetAtTime(+k === song ? level : 0, now, +k === song ? 0.25 : 0.45);
      if (t.quit && performance.now() > t.quit) { t.quit = 0; if (t.el) t.el.pause(); }
    }
  }
  function wake() { startAudio(); if (audio && audio.ctx && audio.ctx.state !== 'running' && !document.hidden) audio.ctx.resume(); }
  document.addEventListener('visibilitychange', () => {
    if (!audio || !audio.ctx) return; const t = audio.track && audio.track[audio.on];
    if (document.hidden) { audio.ctx.suspend(); if (t && t.el) t.el.pause(); } else { audio.ctx.resume(); if (t && t.el) t.el.play().catch(() => {}); }
  });

  // ── frame loop ──
  let cap = 1 << 22, cmd = e.blood_alloc(cap, 16) >>> 0;
  const h = e.vm_open(Number(q.get('seed') || 7) >>> 0, touch ? 1 : 0);
  // Winnings and cars survive a reload where the browser allows it.
  const save = 'formula-blood.2';
  try { const v = JSON.parse(localStorage.getItem(save)); if (v && v.length === 16) { new Uint32Array(e.memory.buffer, inPtr, 16).set(v); e.vm_restore(h, inPtr, 16); } } catch {}
  const sndPtr = e.blood_alloc(384, 16) >>> 0;
  let last = performance.now(), trapped = false;
  function resize() {
    const dpr = Math.min(devicePixelRatio || 1, touch ? 2 : 1.5), W = Math.max(2, Math.round(innerWidth * dpr)), H = Math.max(2, Math.round(innerHeight * dpr));
    if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; }
  }
  function frame(dt) {
    resize();
    const a = new Float32Array(e.memory.buffer, inPtr, N_IN); a.fill(0);
    a[0] = dt; a[1] = canvas.width; a[2] = canvas.height; a[3] = mdx; a[4] = mdy; a[5] = buttons; a[6] = wheel; a[7] = touch ? 1 : 0; mdx = mdy = wheel = 0;
    CODES.forEach((c, k) => { a[8 + k] = pressed.has(c) ? 2 : keys.has(c) ? 1 : 0; }); pressed.clear();
    const pad = navigator.getGamepads && [...navigator.getGamepads()].find(Boolean);
    if (pad) { a[30] = pad.axes[0]; a[31] = pad.axes[1]; a[32] = pad.axes[2]; a[33] = pad.axes[3]; a[34] = pad.buttons[7]?.value || 0; a[35] = pad.buttons[6]?.value || 0; let m = 0; pad.buttons.forEach((b, k) => { if (b.pressed) m |= 1 << k; }); a[36] = m; }
    let k = 40; for (const t of touches.values()) { if (k > 57) break; a[k++] = t[2] + 1; a[k++] = t[0]; a[k++] = t[1]; } for (const id of ended) touches.delete(id); ended.clear();
    let n = e.vm_step(h, inPtr, N_IN) >>> 0;
    if (n * 4 > cap) { e.blood_free(cmd, cap); cap = n * 5; cmd = e.blood_alloc(cap, 16) >>> 0; if (!cmd) fail('Out of memory.'); }
    n = e.vm_pull(h, cmd, cap >> 2) >>> 0;
    run(new Uint32Array(e.memory.buffer, cmd, n), new Float32Array(e.memory.buffer, cmd, n), n);
    if (e.vm_save(h, inPtr, 16)) { try { localStorage.setItem(save, JSON.stringify([...new Uint32Array(e.memory.buffer, inPtr, 16)])); } catch {} }
    if (audio && audio.track) { e.vm_sound(h, sndPtr, 96); const m = new Float32Array(e.memory.buffer, sndPtr, 96).slice(); audio.post(m); music(m[40], m[41], m[42]); }
  }
  window.vm = { e, h, frame, keys, pressed, touches, gl, canvas, audio: () => audio };
  document.getElementById('msg').remove();
  if (window.VM_KEEP) { window.vmReady = true; return; }
  (function loop(now) {
    if (trapped) return; requestAnimationFrame(loop);
    const dt = Math.min(0.1, Math.max(0.001, (now - last) / 1000)) || 0.016; last = now;
    try { frame(dt); } catch (err) { trapped = true; console.error(err); throw err; }
  })(last);
})();
