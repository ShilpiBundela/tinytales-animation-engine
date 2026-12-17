import tempfile
import unittest
import wave
from pathlib import Path
from music_providers import MusicLibrary,MusicGen
from providers import ProviderError,Router,Budget

def wav(path):
    with wave.open(str(path),"wb") as w:
        w.setparams((1,2,16000,0,"NONE","not compressed"))
        w.writeframes(b"\x00\x00"*1600)

class MusicTests(unittest.TestCase):
    def test_library(self):
        with tempfile.TemporaryDirectory() as d:
            wav(Path(d)/"calm.wav")
            p=MusicLibrary(d,{"calm":{"path":"calm.wav","license":"test","source":"synthetic fixture","commercial_use":True}})
            result=Router({"library":p},Budget(0)).generate({"kind":"music","track":"calm"},["library"],key="a")
            self.assertAlmostEqual(result["duration"],0.1)
    def test_library_rejects_unlicensed_and_escape(self):
        with tempfile.TemporaryDirectory() as d:
            for entry in ({"path":"a.wav"},{"path":"../a.wav","license":"test","source":"fixture","commercial_use":True}):
                with self.assertRaises(ProviderError):
                    MusicLibrary(d,{"a":entry}).generate({"track":"a"},timeout=1,key="a")
    def test_musicgen_cache(self):
        with tempfile.TemporaryDirectory() as d:
            calls=[]
            def runner(args,**kwargs):
                calls.append(args)
                self.assertEqual(kwargs["env"]["HF_HUB_OFFLINE"],"1")
                wav(args[3])
            p=MusicGen(Path(d)/"cache",d,enabled=True,runner=runner,license_id="preview")
            req={"prompt":"gentle instrumental","commercial_use":False}
            a=p.generate(req,timeout=1,key="a")
            b=p.generate(req,timeout=1,key="b")
            self.assertEqual(a.output["path"],b.output["path"])
            self.assertTrue(b.output["cached"])
            self.assertEqual(len(calls),1)
    def test_musicgen_blocks_commercial_and_disabled(self):
        with tempfile.TemporaryDirectory() as d:
            p=MusicGen(d,d,license_id="preview",runner=lambda *a,**k:self.fail("worker called"))
            for req in ({"prompt":"calm"},{"prompt":"calm","commercial_use":False}):
                with self.assertRaises(ProviderError):
                    p.generate(req,timeout=1,key="a")
