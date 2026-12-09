"""Per-video-frame RMS loudness envelope of a voice track (for 60 fps lip-sync).
usage: python extract_rms.py <voice.(mp3|wav)> <fps> <out.json>
ffmpeg decodes to 16 kHz mono s16le; stdlib only (array + math). Output: {"fps", "rms": [0..1 per frame], "p95"}."""
import array, json, math, subprocess, sys

def main(src, fps, out):
    fps = int(fps); sr = 16000
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-ac', '1', '-ar', str(sr), '-f', 's16le', '-'], capture_output=True, check=True).stdout
    pcm = array.array('h'); pcm.frombytes(raw[: len(raw) // 2 * 2])
    hop = sr / fps; n = int(len(pcm) / hop) + 1; win = int(hop * 1.5)
    rms = []
    for i in range(n):
        c = int(i * hop); a = max(0, c - win // 2); b = min(len(pcm), c + win // 2)
        seg = pcm[a:b]; rms.append(math.sqrt(sum(v * v for v in seg) / len(seg)) / 32768 if seg else 0.0)
    p95 = sorted(rms)[int(len(rms) * 0.95)] or 1e-6
    json.dump({'fps': fps, 'p95': p95, 'rms': [round(min(1.0, v / p95), 3) for v in rms]}, open(out, 'w'))
    print(f'rms frames={n} p95={p95:.4f}')

if __name__ == '__main__':
    main(*sys.argv[1:4])
