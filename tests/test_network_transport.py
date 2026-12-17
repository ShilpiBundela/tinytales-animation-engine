import unittest
from unittest.mock import patch
import subprocess
import tempfile
from pathlib import Path
from network_transport import bounded_request,NetworkDeadline
from video_providers import RunwayVideo

class NetworkTests(unittest.TestCase):
    @patch("network_transport.subprocess.run",side_effect=subprocess.TimeoutExpired("worker",1))
    def test_timeout(self,run):
        with self.assertRaises(NetworkDeadline):
            bounded_request("POST","https://example.com",{"Authorization":"secret"},{},1)
        self.assertNotIn("secret",str(run.call_args.args))
    @patch.dict("os.environ",{"RUNWAYML_API_SECRET":"fake"})
    def test_cancel_known_task(self):
        with tempfile.TemporaryDirectory() as d:
            calls=[]
            def transport(method,*args):
                calls.append(method)
                if method=="POST": return {"id":"task"}
                if method=="GET": raise NetworkDeadline("timeout")
                return {}
            p=RunwayVideo(Path(d)/"tasks.db","model",100,enabled=True,transport=transport,cancel_on_timeout=True)
            with self.assertRaises(NetworkDeadline):
                p.generate({"prompt":"calm","image_url":"https://example.com/a.png"},timeout=1,key="a")
            self.assertEqual(calls,["POST","GET","DELETE"])
