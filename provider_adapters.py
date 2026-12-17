"""Opt-in text and vision adapters; no network access by default."""
import json
import os
import urllib.request
import urllib.error
from providers import Response, ProviderError, money

def post_json(url, headers, body, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type":"application/json", **headers}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            raw = res.read(24_000_001)
            if len(raw) > 24_000_000:
                raise ValueError("response too large")
            return json.loads(raw)
    except (urllib.error.URLError, ValueError, OSError):
        raise ProviderError("provider transport failed") from None

class TextProvider:
    def __init__(self, model, max_cost_micros, *, enabled=False, transport=post_json, max_tokens=1024):
        self.model = model
        self.cost = money(max_cost_micros)
        if not self.cost or type(max_tokens) is not int or not 1 <= max_tokens <= 4096:
            raise ValueError("positive cost ceiling and bounded output required")
        self.enabled, self.transport, self.max_tokens = enabled, transport, max_tokens

    def quote(self, request):
        return self.cost

    def inputs(self, request):
        if not self.enabled:
            raise ProviderError("live provider disabled")
        secret = os.environ.get(self.env)
        if not secret:
            raise ProviderError("provider credentials missing")
        data = request.get("payload", request)
        prompt = data.get("prompt")
        if not isinstance(prompt,str) or not prompt or len(prompt.encode()) > 16000:
            raise ProviderError("prompt must be 1–16000 UTF-8 bytes")
        image = data.get("image_base64")
        if image is not None:
            import base64
            try:
                if not isinstance(image,str) or len(image)>2_000_000 or not base64.b64decode(image,validate=True).startswith(b"\x89PNG\r\n\x1a\n"):
                    raise ValueError()
            except (ValueError,TypeError):
                raise ProviderError("expected bounded base64 PNG") from None
        return secret,prompt,image

class OpenAIProvider(TextProvider):
    env = "OPENAI_API_KEY"
    def generate(self, request, *, timeout, key):
        secret,prompt,image = self.inputs(request)
        content = [{"type":"text","text":prompt}]
        if image:
            content.append({"type":"image_url","image_url":{"url":"data:image/png;base64,"+image}})
        data = self.transport("https://api.openai.com/v1/chat/completions",
                              {"Authorization":"Bearer "+secret},
                              {"model":self.model,"messages":[{"role":"user","content":content}],
                               "max_completion_tokens":self.max_tokens},timeout)
        try:
            text = data["choices"][0]["message"]["content"]
            if not isinstance(text,str) or not text.strip():
                raise ValueError()
        except (KeyError,IndexError,TypeError,ValueError):
            raise ProviderError("invalid OpenAI response") from None
        return Response({"text":text,"provider":"openai"},self.cost)

class GeminiProvider(TextProvider):
    env = "GEMINI_API_KEY"
    def generate(self, request, *, timeout, key):
        secret,prompt,image = self.inputs(request)
        import re
        if not re.fullmatch(r"[A-Za-z0-9._-]+",self.model):
            raise ProviderError("invalid Gemini model")
        parts = [{"text":prompt}]
        if image:
            parts.append({"inline_data":{"mime_type":"image/png","data":image}})
        data = self.transport("https://generativelanguage.googleapis.com/v1beta/models/"+self.model+":generateContent",
                              {"x-goog-api-key":secret},
                              {"contents":[{"parts":parts}],"generationConfig":{"maxOutputTokens":self.max_tokens}},timeout)
        try:
            text = "".join(p["text"] for p in data["candidates"][0]["content"]["parts"] if "text" in p)
            if not text.strip():
                raise ValueError()
        except (KeyError,IndexError,TypeError,ValueError):
            raise ProviderError("invalid Gemini response") from None
        return Response({"text":text,"provider":"gemini"},self.cost)
