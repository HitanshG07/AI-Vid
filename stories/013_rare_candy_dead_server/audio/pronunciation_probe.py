import os,sys,subprocess
from pathlib import Path
import numpy as np,soundfile as sf
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TRANSFORMERS_OFFLINE']='1'
sys.path[:0]=['.kokoro_deps','pipeline']
from kokoro import KPipeline
from voice_subs import _setup_cuda_dlls
from faster_whisper import WhisperModel
_setup_cuda_dlls()
pipe=KPipeline(lang_code='a')
model=WhisperModel('small.en',device='cuda',compute_type='float16')
for value in ('rare','[rare](/ɹˈɛɹ/)','[rare](/ɹˈæɹ/)','[rare](/ɹˈɛəɹ/)'):
    a=np.concatenate([r.audio.detach().cpu().numpy().reshape(-1) for r in pipe(
        f'Hey traveler... want a {value} badge?',voice='am_fenrir',speed=.86)])
    fx=subprocess.run(['ffmpeg','-v','error','-f','f32le','-ar','24000','-ac','1',
        '-i','pipe:0','-af','asetrate=19680,aresample=16000,atempo=1.12,aecho=0.8:0.85:40|85:0.30|0.15',
        '-f','f32le','pipe:1'],input=a.astype(np.float32).tobytes(),capture_output=True,check=True)
    segs,_=model.transcribe(np.frombuffer(fx.stdout,dtype=np.float32),condition_on_previous_text=False)
    print(repr(value),' '.join(s.text.strip() for s in segs),flush=True)
