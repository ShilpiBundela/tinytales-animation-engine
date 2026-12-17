import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from video_providers import RunwayVideo,KlingVideo
from providers import ProviderError,Router,Budget

REQ={"kind":"video","prompt":"gentle movement","image_url":"https://example.com/tree.png"}
class VideoTests(unittest.TestCase):
    @patch.dict("os.environ",{"RUNWAYML_API_SECRET":"fake"})
    def test_submit_poll_resume(self):
        with tempfile.TemporaryDirectory() as d:
            calls=[]
            def transport(method,url,headers,body,timeout):
                calls.append(method)
                if method=="POST": return {"id":"task1"}
                return {"status":"SUCCEEDED","output":["https://example.com/clip.mp4"]}
            p=RunwayVideo(Path(d)/"tasks.db","seedance2_5",100,enabled=True,transport=transport)
            router=Router({"video":p},Budget(200))
            for _ in range(2):
                self.assertEqual(router.generate(REQ,["video"],key="a")["task_id"],"task1")
            self.assertEqual(calls,["POST","GET","GET"])
    @patch.dict("os.environ",{"RUNWAYML_API_SECRET":"fake"})
    def test_ambiguous_submission_not_repeated(self):
        with tempfile.TemporaryDirectory() as d:
            calls=[]
            def transport(*args):
                calls.append(args)
                raise ProviderError("lost response")
            p=RunwayVideo(Path(d)/"tasks.db","seedance2_5",100,enabled=True,transport=transport)
            for _ in range(2):
                with self.assertRaises(ProviderError):
                    p.generate(REQ,timeout=1,key="a")
            self.assertEqual(len(calls),1)
    def test_kling_and_disabled(self):
        with tempfile.TemporaryDirectory() as d:
            p=KlingVideo(Path(d)/"tasks.db",100,transport=lambda *a:self.fail("network"))
            self.assertFalse(p.body(REQ)["audio"])
            self.assertTrue(p.body(REQ)["model"].startswith("kling"))
            with self.assertRaises(ProviderError):
                p.generate(REQ,timeout=1,key="a")
    @patch.dict("os.environ",{"RUNWAYML_API_SECRET":"fake"})
    def test_failed_task(self):
        with tempfile.TemporaryDirectory() as d:
            p=KlingVideo(Path(d)/"tasks.db",100,enabled=True,transport=lambda method,*a:{"id":"task"} if method=="POST" else {"status":"FAILED"})
            with self.assertRaises(ProviderError):
                p.generate(REQ,timeout=1,key="a")
