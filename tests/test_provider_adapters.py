import unittest
from unittest.mock import patch
from provider_adapters import OpenAIProvider, GeminiProvider
from providers import Router, Budget, MockProvider, ProviderError

class AdapterTests(unittest.TestCase):
    def test_disabled_never_calls_transport(self):
        def forbidden(*args):
            self.fail("network called")
        p=OpenAIProvider("model",100,transport=forbidden)
        router=Router({"live":p,"mock":MockProvider()},Budget(100))
        self.assertTrue(router.generate({"kind":"text","prompt":"hello"},["live","mock"],key="a")["mock"])

    @patch.dict("os.environ",{"OPENAI_API_KEY":"fake","GEMINI_API_KEY":"fake"})
    def test_openai_and_gemini(self):
        calls=[]
        def transport(url,headers,body,timeout):
            calls.append((url,headers,body,timeout))
            if "openai" in url:
                return {"choices":[{"message":{"content":"story"}}]}
            return {"candidates":[{"content":{"parts":[{"text":"story"}]}}]}
        for cls in (OpenAIProvider,GeminiProvider):
            p=cls("model",100,enabled=True,transport=transport)
            result=Router({"p":p},Budget(100)).generate({"kind":"text","prompt":"hello"},["p"],key="a")
            self.assertEqual(result["text"],"story")
        self.assertEqual(len(calls),2)
        self.assertEqual(calls[0][2]["max_completion_tokens"],1024)
        self.assertEqual(calls[1][2]["generationConfig"]["maxOutputTokens"],1024)

    @patch.dict("os.environ",{"OPENAI_API_KEY":"fake"})
    def test_invalid_response_fallback(self):
        p=OpenAIProvider("model",100,enabled=True,transport=lambda *a:{})
        router=Router({"p":p,"mock":MockProvider()},Budget(100))
        self.assertTrue(router.generate({"kind":"text","prompt":"hello"},["p","mock"],key="a")["mock"])
        self.assertEqual(router.budget.used,100)
