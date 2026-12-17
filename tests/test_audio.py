import unittest, tempfile, subprocess, wave, struct, math, json
from pathlib import Path
from audio import validate_audio, audio_arguments

class AudioTests(unittest.TestCase):
    def test_silent(self):
        self.assertEqual(audio_arguments([], ".", 2), ([], ["-an"]))

    def test_invalid(self):
        for track in [{"kind":"bad","path":"a.wav"}, {"kind":"music","path":"../a.wav"}, {"kind":"music","path":"a.wav","start":2}, {"kind":"music","path":"a.wav","volume":float("nan")}]:
            with self.subTest(track=track), self.assertRaises(ValueError):
                validate_audio([track], 2)

    def test_mix_and_timing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, freq in (("voice.wav",440),("music.wav",660)):
                with wave.open(str(root/name),"wb") as w:
                    w.setparams((1,2,48000,0,"NONE","not compressed"))
                    w.writeframes(b"".join(struct.pack("<h",int(8000*math.sin(2*math.pi*freq*i/48000))) for i in range(24000)))
            tracks = [{"kind":"narration","path":"voice.wav","start":0.5},{"kind":"music","path":"music.wav","start":1,"volume":0.5}]
            inputs, options = audio_arguments(tracks, root, 2)
            out = root/"mix.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=s=32x32:r=10:d=2"]+inputs+options+["-c:v","libx264",str(out)],check=True,timeout=30)
            raw = subprocess.check_output(["ffmpeg","-v","error","-i",str(out),"-map","0:a","-ac","1","-ar","48000","-f","s16le","-"],timeout=30)
            samples = struct.unpack("<"+"h"*(len(raw)//2),raw)
            def peak(a,b):
                return max(abs(x) for x in samples[int(a*48000):int(b*48000)])
            self.assertLess(peak(0.1,0.4),100)
            self.assertGreater(peak(0.6,0.9),1000)
            self.assertGreater(peak(1.1,1.4),500)
            self.assertLess(peak(1.6,1.9),100)
            self.assertAlmostEqual(len(samples)/48000,2,delta=0.05)

    def test_scene_clock_anchor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with wave.open(str(root/"tone.wav"),"wb") as w:
                w.setparams((1,2,48000,0,"NONE","not compressed"))
                w.writeframes(b"".join(struct.pack("<h",int(8000*math.sin(2*math.pi*440*i/48000))) for i in range(24000)))
            tracks = [{"kind":"dialogue","path":"tone.wav","start":1.25},{"kind":"music","path":"tone.wav","start":0.75,"duration":0.25}]
            inputs, options = audio_arguments(tracks,root,2)
            raw = subprocess.check_output(["ffmpeg","-v","error","-f","lavfi","-i","color=s=32x32:r=10:d=2"]+inputs+["-filter_complex",options[1],"-map","[mix]","-ac","1","-f","s16le","-"],timeout=30)
            samples = struct.unpack("<"+"h"*(len(raw)//2),raw)
            def peak(a,b):
                return max(abs(x) for x in samples[int(a*48000):int(b*48000)])
            self.assertEqual(len(samples),96000)
            self.assertLess(peak(0.1,0.6),100)
            self.assertGreater(peak(0.8,0.95),1000)
            self.assertLess(peak(1.05,1.2),100)
            self.assertGreater(peak(1.3,1.65),1000)
            self.assertLess(peak(1.8,1.95),100)
