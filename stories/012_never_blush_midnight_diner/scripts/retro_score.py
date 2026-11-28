"""Synthesize an original quiet, detuned diner instrumental."""
import wave

import numpy as np

def write_score(path, duration=38, alarm=20):
    rate = 24000
    track = np.zeros(round(rate*duration))
    beat = .53

    def note(at,dur,midi,volume,kind):
        start = round(at*rate)
        n = min(round(dur*rate),len(track)-start)
        if n <= 0:
            return
        t = np.arange(n)/rate
        f = 440*2**((midi-69)/12)
        phase = 2*np.pi*f*t + .55*np.sin(2*np.pi*2.6*(t+at))
        envelope = np.minimum(t/.018,1)*np.exp(-4*t/dur)
        shape = np.sin(phase)
        if kind == "keys":
            shape += .35*np.sin(2*phase)+.13*np.sin(3*phase)
        else:
            shape += .19*np.sin(2*phase)
        track[start:start+n] += volume*shape*envelope

    changes = (
        ((53,57,60,64),41), ((50,53,57,60),38),
        ((55,58,62,65),43), ((48,52,58,62),36)
    )
    for bar in range(int(np.ceil(duration/(4*beat)))):
        chord,bass = changes[bar%len(changes)]
        at = bar*4*beat
        for step in (0,2):
            note(at+step*beat,.75,bass+(7 if step else 0),.24,"bass")
        for step in (.68,1.67,2.68,3.67):
            for pitch in chord:
                note(at+step*beat,.47,pitch,.051,"keys")
        if bar < 10:
            for step,pitch in zip((0,1.7,2.7,3.7),(chord[-1]+12,chord[-2]+12,chord[-3]+12,chord[-1]+12)):
                note(at+step*beat,.42,pitch,.068,"keys")
    t = np.arange(len(track))/rate
    track *= np.where(t<alarm,1,.53)
    track *= np.minimum(1,np.minimum(t/.25,(duration-t)/.23))
    with wave.open(str(path),"wb") as out:
        out.setparams((1,2,rate,0,"NONE","not compressed"))
        out.writeframes(np.int16(np.clip(track,-1,1)*32767).tobytes())
