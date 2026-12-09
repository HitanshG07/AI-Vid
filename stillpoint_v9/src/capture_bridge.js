// In-page fast capture: the page drives its own frame loop (one Playwright call per batch, not per frame).
// Primary: WebCodecs H.264 (NVENC via prefer-hardware), Annex-B, keyframe every `gop`, chunks POSTed in binary batches
// to the Node server (/cap/<id>) -> raw .h264 -> ffmpeg -c copy.  Fallback: canvas.toBlob JPEG POSTed per frame (mjpeg).
const POST_BYTES = 2 << 20;

async function post(id, parts) {
  if (!parts.length) return;
  const r = await fetch(`/cap/${id}`, { method: 'POST', body: new Blob(parts) });
  if (!r.ok) throw new Error('capture POST ' + r.status);
}

export async function pickCodec(w, h, fps, bitrate) {
  for (const hw of ['prefer-hardware', 'no-preference']) {
    const cfg = { codec: 'avc1.640034', width: w, height: h, framerate: fps, bitrate, bitrateMode: 'variable',
      hardwareAcceleration: hw, latencyMode: 'quality', avc: { format: 'annexb' } };
    try { const s = await VideoEncoder.isConfigSupported(cfg); if (s.supported) return cfg; } catch {}
  }
  return null;
}

// renderFrame(f) must draw frame f into `canvas`.  Returns { mode, frames, ms, black, codec }.
export async function captureRange({ id, canvas, frames, fps, renderFrame, bitrate = 4_500_000, gop = 60, probe }) {
  const t0 = performance.now(); let black = 0;
  const cfg = typeof VideoEncoder !== 'undefined' ? await pickCodec(canvas.width, canvas.height, fps, bitrate) : null;
  if (cfg) {
    let buf = [], bytes = 0, err = null, pending = Promise.resolve();
    const enc = new VideoEncoder({
      output: (chunk) => { const b = new Uint8Array(chunk.byteLength); chunk.copyTo(b); buf.push(b); bytes += b.length;
        if (bytes >= POST_BYTES) { const p = buf; buf = []; bytes = 0; pending = pending.then(() => post(id, p)); } },
      error: (e) => { err = e; } });
    enc.configure(cfg);
    for (let f = 0; f < frames; f++) {
      if (err) throw err;
      renderFrame(f);
      if (probe && f % 30 === 0 && probe()) black++;
      const vf = new VideoFrame(canvas, { timestamp: Math.round((f * 1e6) / fps), duration: Math.round(1e6 / fps) });
      enc.encode(vf, { keyFrame: f % gop === 0 });
      vf.close();                                                    // never hold GPU frames across 2,400 frames
      while (enc.encodeQueueSize > 3) await new Promise((r) => setTimeout(r, 0));   // backpressure
    }
    await enc.flush(); enc.close();
    pending = pending.then(() => post(id, buf)); await pending;
    if (err) throw err;
    return { mode: 'webcodecs', codec: cfg.codec, hw: cfg.hardwareAcceleration, frames, black, ms: performance.now() - t0 };
  }
  for (let f = 0; f < frames; f++) {                                 // fallback: JPEG per frame
    renderFrame(f);
    if (probe && f % 30 === 0 && probe()) black++;
    const b = await new Promise((r) => canvas.toBlob(r, 'image/jpeg', 0.95));
    await post(id, [b]);
  }
  return { mode: 'jpeg', frames, black, ms: performance.now() - t0 };
}

// 16x16 grid luma probe over the WHOLE frame (dark close-ups with any lit region never false-trigger): true when near black.
export function blackProbe(gl) {
  const px = new Uint8Array(4), W = gl.drawingBufferWidth, H = gl.drawingBufferHeight; let sum = 0;
  for (let j = 0; j < 16; j++) for (let i = 0; i < 16; i++) {
    gl.readPixels(Math.floor(((i + 0.5) / 16) * W), Math.floor(((j + 0.5) / 16) * H), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
    sum += 0.2126 * px[0] + 0.7152 * px[1] + 0.0722 * px[2];
  }
  return sum / 256 < 4;                                            // mean luma < 4/255
}
