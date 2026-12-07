"""Final mux: voice + frame-exact micro-SFX + ducked BGM + burned safe-zone captions -> final_60fps.mp4.
usage: python mux_audio.py <story.json> <video.mp4> <cues.json> <out.mp4> <sfx_dir>
cues.json (written by render_episode.mjs): {fps, frames, sfx:[{file, frame, gain}], shots:[{id, f0, f1, boxes:[[y0,y1,x0,x1] px from bottom]}]}
Captions: words.json grouped into <= 3-word chunks (break on punctuation / pauses). MarginV is chosen ONCE PER SHOT
(9:16 default 585 px @ 1440x2560; 16:9 default 120 px @ 2560x1440; size read from cues.json): it only moves if a face / counter box would overlap the caption band."""
import json, os, subprocess, sys

FALLBACK_HIGHLIGHT = {'ZERO', 'ONE', 'NO', 'HELP', 'NEVER', 'FOREVER', 'STONE', 'HOLD', 'STILL-PIN', 'SLATE', 'MONUMENT', 'KOVA'}

def layout(W, H):
    if W > H:   # 16:9 landscape
        return dict(W=W, H=H, BAND=160, CANDIDATES=[120, 200, 80], FONT=72, ML=140, MR=140)
    return dict(W=W, H=H, BAND=240, CANDIDATES=[585, 430, 300, 760, 980], FONT=96, ML=90, MR=90)

def ass_time(t):
    t = max(0.0, t); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f'{h}:{m:02d}:{s:05.2f}'

def chunks(words):
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        gap = words[i + 1]['start'] - w['end'] if i + 1 < len(words) else 9
        txt = ' '.join(x['word'] for x in cur)
        if len(cur) >= 2 or len(txt) >= 14 or w['word'][-1:] in '.,!?—' or w['word'].endswith('...') or gap > 0.25:
            out.append(cur); cur = []
    if cur: out.append(cur)
    return out

def margin_for(boxes, L):
    W, BAND, CANDIDATES = L['W'], L['BAND'], L['CANDIDATES']
    for mv in CANDIDATES:
        lo, hi = mv, mv + BAND
        if not any(b[0] < hi and b[1] > lo and b[2] < W * 0.92 and b[3] > W * 0.08 for b in boxes):
            return mv, True
    return CANDIDATES[0], False

def highlight_words(story):
    hw = story.get('meta', {}).get('highlight_words')
    return {w.upper() for w in hw} if hw is not None else FALLBACK_HIGHLIGHT

def colorize_chunk(c, gold):
    out = []
    for w in c:
        up = w['word'].upper().replace('—', '-')
        clean = ''.join(ch for ch in up if ch.isalnum() or ch == '-')
        if clean in gold or any(p in gold for p in clean.split('-')):
            out.append(f'{{\\c&H003BD4FF&}}{up}{{\\c&H00FFFFFF&}}')
        else:
            out.append(up)
    return ' '.join(out)

def build_ass(words, cues, path, story):
    L = layout(cues.get('width', 1440), cues.get('height', 2560)); W, H = L['W'], L['H']
    gold = highlight_words(story)
    fps = cues['fps']; shots = cues['shots']
    mv = {s['id']: margin_for(s['boxes'], L) for s in shots}
    styles = sorted({m for m, _ in mv.values()})
    head = ['[Script Info]', 'ScriptType: v4.00+', f'PlayResX: {W}', f'PlayResY: {H}', 'WrapStyle: 2', 'ScaledBorderAndShadow: yes', '',
            '[V4+ Styles]', 'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, '
            'ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding']
    for m in styles:
        head.append(f'Style: Cap{m},Arial Black,{L["FONT"]},&H00FFFFFF,&H0000D7FF,&H00101010,&H96000000,-1,0,0,0,100,100,1,0,1,6,2,2,{L["ML"]},{L["MR"]},{m},1')
    head += ['', '[Events]', 'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text']
    ev = []
    cs = chunks(words)
    for i, c in enumerate(cs):
        t0, t1 = c[0]['start'], c[-1]['end'] + 0.12
        if i + 1 < len(cs): t1 = min(t1, cs[i + 1][0]['start'] - 0.01)       # never two chunks on screen
        f = int(t0 * fps); shot = next((s for s in shots if s['f0'] <= f <= s['f1']), shots[-1])
        text = colorize_chunk(c, gold)
        ev.append(f'Dialogue: 0,{ass_time(t0)},{ass_time(t1)},Cap{mv[shot["id"]][0]},,0,0,0,,{{\\t(0,70,\\fscx108\\fscy108)\\t(70,140,\\fscx100\\fscy100)}}{text}')
    open(path, 'w', encoding='utf-8').write('\n'.join(head + ev) + '\n')
    return {k: {'margin_v': m, 'clear': ok} for k, (m, ok) in mv.items()}

def main(story_path, video, cues_path, out, sfx_dir):
    story = json.load(open(story_path, encoding='utf-8')); root = os.path.dirname(os.path.abspath(story_path)); A = story.get('audio', {})
    cues = json.load(open(cues_path)); fps = cues['fps']; dur = cues['frames'] / fps
    outdir = os.path.dirname(os.path.abspath(out))
    rp = lambda p: os.path.abspath(os.path.join(root, p))
    report = {}
    if A.get('words') and A.get('captions', True):
        report = build_ass(json.load(open(rp(A['words']), encoding='utf-8')), cues, os.path.join(outdir, 'captions.ass'), story)
    inputs, filt, mix = ['-i', os.path.abspath(video)], [], []
    n = 1
    if A.get('voice'):
        inputs += ['-i', rp(A['voice'])]; vi = n; n += 1
        filt.append(f'[{vi}:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[vo][sc]'); mix.append('[vo]')
    if A.get('bgm'):
        inputs += ['-stream_loop', '-1', '-i', rp(A['bgm'])]; bi = n; n += 1
        filt.append(f'[{bi}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:{dur:.3f},volume={A.get("bgm_gain", 0.22)}[bg]')
        if A.get('voice'):
            filt.append('[bg][sc]sidechaincompress=threshold=0.04:ratio=6:attack=15:release=350[bgd]'); mix.append('[bgd]')
        else: mix.append('[bg]')
    elif A.get('voice'): filt.append('[sc]anullsink')
    for i, s in enumerate(cues['sfx']):
        f = s['file'] if os.path.splitext(s['file'])[1] else s['file'] + '.wav'
        inputs += ['-i', os.path.abspath(os.path.join(sfx_dir, f))]
        ms = round(s['frame'] / fps * 1000)                                     # frame-exact: f / fps
        filt.append(f'[{n}:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay={ms}|{ms},volume={s.get("gain", 1) * 0.8}[s{i}]'); mix.append(f'[s{i}]'); n += 1
    filt.append(f'{"".join(mix)}amix=inputs={len(mix)}:normalize=0:duration=longest,atrim=0:{dur:.3f},alimiter=limit=0.95[aout]')
    vf = 'ass=captions.ass' if os.path.exists(os.path.join(outdir, 'captions.ass')) else 'null'
    cmd = ['ffmpeg', '-y', '-v', 'error', *inputs, '-filter_complex', ';'.join(filt), '-map', '0:v', '-map', '[aout]', '-vf', vf,
           '-c:v', 'h264_nvenc', '-preset', 'p5', '-rc', 'vbr', '-b:v', '4.5M', '-maxrate', '6.5M', '-bufsize', '9M', '-pix_fmt', 'yuv420p',
           '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-t', f'{dur:.3f}', os.path.abspath(out)]
    subprocess.run(cmd, check=True, cwd=outdir)
    json.dump(report, open(os.path.join(outdir, 'captions_report.json'), 'w'), indent=1)
    print('muxed', out, 'captions', report and sum(1 for v in report.values() if v['clear']), '/', len(report), 'shots clear')

if __name__ == '__main__':
    main(*sys.argv[1:6])
