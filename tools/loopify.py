"""mp3 -> seamless mono loop wav at a target mean loudness."""
import subprocess, sys, numpy as np, wave
src, dst, start, dur, target_db = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
SR, XF = 22050, 2.5
raw = subprocess.run(["ffmpeg","-v","error","-ss",str(start),"-t",str(dur+XF),"-i",src,"-ac","1","-ar",str(SR),"-f","s16le","-"],capture_output=True,check=True).stdout
x = np.frombuffer(raw, np.int16).astype(np.float32)/32768
F = int(XF*SR); body = x[:-F].copy(); tail = x[-F:]
t = np.linspace(0,1,F)
body[:F] = body[:F]*np.sqrt(t) + tail*np.sqrt(1-t)        # equal-power crossfade: end flows into start
rms = np.sqrt(np.mean(body**2)); gain = 10**(target_db/20)/max(rms,1e-9)
body = np.clip(body*gain, -1, 1)
with wave.open(dst,"wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((body*32767).astype(np.int16).tobytes())
print(dst, len(body)/SR, "s gain", round(20*np.log10(gain),1), "dB")
