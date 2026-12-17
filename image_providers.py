"""Opt-in image generation and content-addressed PNG cache."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
from PIL import Image
from asset_lock import asset_lock
from providers import Response, ProviderError, money
from provider_adapters import post_json

def png_bytes(encoded):
    try:
        if not isinstance(encoded,str) or len(encoded)>20_000_000:
            raise ValueError()
        raw=base64.b64decode(encoded,validate=True)
        with Image.open(io.BytesIO(raw)) as image:
            if image.format!="PNG" or image.width*image.height>4_194_304:
                raise ValueError()
            image.verify()
        return raw
    except (ValueError,OSError,Image.DecompressionBombError):
        raise ProviderError("invalid PNG response") from None

class ImageProvider:
    def __init__(self, cache, model, max_cost_micros, *, enabled=False, transport=post_json):
        self.cache=Path(cache)
        self.model=model
        self.cost=money(max_cost_micros)
        self.enabled=enabled
        self.transport=transport

    def spec(self, request):
        data=request.get("payload",request)
        prompt=data.get("prompt")
        if not isinstance(prompt,str) or not prompt or len(prompt.encode())>16000:
            raise ProviderError("invalid image prompt")
        size=data.get("size","1024x1024")
        if size not in ("1024x1024","1024x1536","1536x1024"):
            raise ProviderError("unsupported image size")
        return {"prompt":prompt,"size":size,"model":self.model,
                "asset_revision":data.get("asset_revision","1")}

    def path(self,spec):
        digest=hashlib.sha256(json.dumps([type(self).__name__,spec],sort_keys=True,allow_nan=False).encode()).hexdigest()
        return self.cache/(digest+".png")

    def cached(self,path):
        try:
            if path.stat().st_size>15_000_000:
                return False
            png_bytes(base64.b64encode(path.read_bytes()).decode())
            return True
        except (OSError,ProviderError):
            return False

    def quote(self,request):
        # Reserve the maximum even on a cache hit to avoid quote/generate races.
        return self.cost

    def generate(self,request,*,timeout,key):
        spec=self.spec(request)
        path=self.path(spec)
        if self.cached(path):
            return Response({"path":str(path),"cached":True,"provider":type(self).__name__},0)
        if not self.enabled:
            raise ProviderError("image generation disabled")
        with asset_lock(path,timeout) as timeout:
            if self.cached(path):
                return Response({"path":str(path),"cached":True,"provider":type(self).__name__},0)
            raw=png_bytes(self.fetch(spec,timeout))
            self.cache.mkdir(parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=self.cache,delete=False) as f:
                temp=Path(f.name)
                try:
                    f.write(raw)
                    f.flush()
                    os.fsync(f.fileno())
                except BaseException:
                    temp.unlink(missing_ok=True)
                    raise
            try:
                os.replace(temp,path)
            finally:
                temp.unlink(missing_ok=True)
            return Response({"path":str(path),"cached":False,"provider":type(self).__name__},self.cost)

class OpenAIImages(ImageProvider):
    def __init__(self,cache,model,max_cost_micros,**kwargs):
        super().__init__(cache,model,max_cost_micros,**kwargs)
        if not self.cost:
            raise ValueError("positive paid cost ceiling required")

    def fetch(self,spec,timeout):
        secret=os.environ.get("OPENAI_API_KEY")
        if not secret:
            raise ProviderError("OpenAI credentials missing")
        result=self.transport("https://api.openai.com/v1/images/generations",
            {"Authorization":"Bearer "+secret},
            {"model":self.model,"prompt":spec["prompt"],"size":spec["size"],"n":1,
             "output_format":"png"},timeout)
        try:
            return result["data"][0]["b64_json"]
        except (KeyError,IndexError,TypeError):
            raise ProviderError("invalid image response") from None

class StableDiffusion(ImageProvider):
    """Local AUTOMATIC1111 server started separately with --api."""
    def __init__(self,cache,model,*,enabled=False,transport=post_json,port=7860):
        super().__init__(cache,model,0,enabled=enabled,transport=transport)
        if type(port) is not int or not 1<=port<=65535:
            raise ValueError("invalid port")
        self.port=port

    def spec(self,request):
        spec=super().spec(request)
        seed=request.get("payload",request).get("seed",42)
        if type(seed) is not int or not 0<=seed<=4294967295:
            raise ProviderError("invalid seed")
        return dict(spec,seed=seed)

    def fetch(self,spec,timeout):
        width,height=map(int,spec["size"].split("x"))
        result=self.transport(f"http://127.0.0.1:{self.port}/sdapi/v1/txt2img",{},
            {"prompt":spec["prompt"],"width":width,"height":height,"seed":spec["seed"],
             "steps":20,"batch_size":1,"n_iter":1,
             "override_settings":{"sd_model_checkpoint":self.model}},timeout)
        try:
            return result["images"][0]
        except (KeyError,IndexError,TypeError):
            raise ProviderError("invalid local image response") from None
