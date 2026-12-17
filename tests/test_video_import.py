import unittest
from video_import import import_clip
from providers import ProviderError

class VideoImportTests(unittest.TestCase):
    def test_reject_unapproved_urls(self):
        for url in ("http://example.com/a","https://other.com/a","https://user@example.com/a"):
            with self.assertRaises(ProviderError):
                import_clip(url,"unused.mp4",allowed_hosts={"example.com"})
