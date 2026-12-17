import base64
import io
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from PIL import Image
from image_providers import OpenAIImages, StableDiffusion
from providers import Router,Budget,ProviderError

def sample():
    buf=io.BytesIO()
    Image.new("RGB",(8,8)).save(buf,format="PNG")
    return base64.b64encode(buf.getvalue()).decode()

class ImageTests(unittest.TestCase):
    @patch.dict("os.environ",{"OPENAI_API_KEY":"fake"})
    def test_openai_cache(self):
        with tempfile.TemporaryDirectory() as d:
            calls=[]
            def transport(*args):
                calls.append(args)
                return {"data":[{"b64_json":sample()}]}
            p=OpenAIImages(d,"gpt-image-1",100,enabled=True,transport=transport)
            budget=Budget(200)
            router=Router({"p":p},budget)
            req={"kind":"image","prompt":"generic tree"}
            a=router.generate(req,["p"],key="a")
            b=router.generate(req,["p"],key="b")
            self.assertEqual(a["path"],b["path"])
            self.assertTrue(b["cached"])
            self.assertTrue(Path(a["path"]).is_file())
            self.assertEqual(len(calls),1)
            self.assertEqual(budget.used,100)
    def test_local_seed_and_revision(self):
        with tempfile.TemporaryDirectory() as d:
            calls=[]
            def transport(*args):
                calls.append(args)
                return {"images":[sample()]}
            p=StableDiffusion(d,"checkpoint",enabled=True,transport=transport)
            req={"kind":"image","prompt":"tree","seed":7}
            a=p.generate(req,timeout=1,key="a")
            b=p.generate(dict(req,asset_revision="2"),timeout=1,key="b")
            self.assertNotEqual(a.output["path"],b.output["path"])
            self.assertEqual(calls[0][2]["seed"],7)
            self.assertTrue(calls[0][0].startswith("http://127.0.0.1:"))
    def test_disabled_and_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            p=StableDiffusion(d,"checkpoint",transport=lambda *a:self.fail("network"))
            with self.assertRaises(ProviderError):
                p.generate({"prompt":"tree"},timeout=1,key="a")
            p=StableDiffusion(d,"checkpoint",enabled=True,transport=lambda *a:{"images":["bad"]})
            with self.assertRaises(ProviderError):
                p.generate({"prompt":"tree"},timeout=1,key="a")
            self.assertEqual(list(Path(d).glob("*.png")),[])
