import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch
from voice_providers import ElevenLabs,Piper
from providers import Router,Budget,ProviderError

class VoiceTests(unittest.TestCase):
    @patch.dict("os.environ",{"ELEVENLABS_API_KEY":"fake"})
    def test_elevenlabs_cache_and_budget(self):
        with tempfile.TemporaryDirectory() as d:
            calls=[]
            def transport(*args):
                calls.append(args)
                return b"\x00\x00"*2400
            p=ElevenLabs(d,{"mimi":"voice1"},"model",100,enabled=True,transport=transport)
            router=Router({"voice":p},Budget(200))
            req={"kind":"voice","text":"Hello","voice":"mimi"}
            a=router.generate(req,["voice"],key="a")
            b=router.generate(req,["voice"],key="b")
            self.assertAlmostEqual(a["duration"],0.1)
            self.assertTrue(b["cached"])
            self.assertEqual(a["path"],b["path"])
            self.assertEqual(len(calls),1)
            self.assertEqual(router.budget.used,100)
    def test_piper_local(self):
        with tempfile.TemporaryDirectory() as d:
            model=Path(d)/"voice.onnx"
            model.touch()
            def runner(args,**kwargs):
                self.assertEqual(kwargs["input"],b"Hello")
                with wave.open(args[-1],"wb") as w:
                    w.setparams((1,2,16000,0,"NONE","not compressed"))
                    w.writeframes(b"\x00\x00"*1600)
            p=Piper(Path(d)/"cache",{"buddy":str(model)},enabled=True,runner=runner)
            result=p.generate({"text":"Hello","voice":"buddy"},timeout=2,key="a")
            self.assertAlmostEqual(result.output["duration"],0.1)
            self.assertEqual(result.cost_micros,0)
    def test_disabled_and_unknown_voice(self):
        with tempfile.TemporaryDirectory() as d:
            p=ElevenLabs(d,{"mimi":"voice1"},"model",100,transport=lambda *a:self.fail("network"))
            for voice in ("mimi","unknown"):
                with self.assertRaises(ProviderError):
                    p.generate({"text":"Hello","voice":voice},timeout=1,key="a")
    @patch.dict("os.environ",{"ELEVENLABS_API_KEY":"fake"})
    def test_invalid_pcm(self):
        with tempfile.TemporaryDirectory() as d:
            p=ElevenLabs(d,{"mimi":"voice1"},"model",100,enabled=True,transport=lambda *a:b"x")
            with self.assertRaises(ProviderError):
                p.generate({"text":"Hello","voice":"mimi"},timeout=1,key="a")
            self.assertEqual(list(Path(d).glob("*.wav")),[])
