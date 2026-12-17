"""Offline music library and optional local MusicGen worker."""
import hashlib
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
from asset_lock import asset_lock
from providers import Response, ProviderError
from voice_providers import validate_wav

class MusicLibrary:
    def __init__(self,root,tracks):
        self.root=Path(root).resolve()
        self.tracks=dict(tracks)

    def quote(self,request):
        return 0

    def generate(self,request,*,timeout,key):
        data=request.get("payload",request)
        track=data.get("track")
        if not isinstance(track,str) or track not in self.tracks:
            raise ProviderError("unknown music track")
        entry=self.tracks[track]
        if not entry.get("license") or not entry.get("source") or entry.get("commercial_use") is not True:
            raise ProviderError("commercial music rights not recorded")
        path=(self.root/entry["path"]).resolve()
        if not path.is_relative_to(self.root):
            raise ProviderError("music path outside library")
        duration=validate_wav(path)
        return Response({"path":str(path),"duration":duration,"track":track,
                         "license":entry["license"],"source":entry["source"],
                         "attribution":entry.get("attribution","")})

class MusicGen:
    def __init__(self,cache,model,*,enabled=False,runner=subprocess.run,license_id=None):
        self.cache=Path(cache)
        self.model=str(Path(model).resolve())
        self.enabled=enabled
        self.runner=runner
        self.license_id=license_id

    def quote(self,request):
        return 0

    def generate(self,request,*,timeout,key):
        data=request.get("payload",request)
        prompt=data.get("prompt")
        seconds=data.get("seconds",10)
        seed=data.get("seed",42)
        if not isinstance(prompt,str) or not prompt.strip() or len(prompt.encode())>2000 or type(seconds) is not int or not 1<=seconds<=30 or type(seed) is not int or not 0<=seed<2**32:
            raise ProviderError("invalid music generation specification")
        if data.get("commercial_use",True) is not False:
            raise ProviderError("MusicGen adapter restricted to noncommercial previews")
        if not self.license_id:
            raise ProviderError("model license must be recorded")
        spec=[self.model,self.license_id,prompt,seconds,seed,data.get("asset_revision","1")]
        digest=hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest()
        path=self.cache/(digest+".wav")
        try:
            duration=validate_wav(path)
            return Response({"path":str(path),"duration":duration,"cached":True,"commercial_use":False,"license":self.license_id})
        except ProviderError:
            pass
        if not self.enabled or not Path(self.model).is_dir():
            raise ProviderError("local MusicGen disabled or model missing")
        with asset_lock(path,timeout) as timeout:
            try:
                duration=validate_wav(path)
                return Response({"path":str(path),"duration":duration,"cached":True,"commercial_use":False,"license":self.license_id})
            except ProviderError:
                pass
            self.cache.mkdir(parents=True,exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.cache) as d:
                temp=Path(d)/"music.wav"
                env=dict(os.environ,HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
                try:
                    self.runner([sys.executable,str(Path(__file__).with_name("musicgen_worker.py")),self.model,str(temp),str(seconds),str(seed)],
                                input=prompt.encode(),env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=timeout)
                except (OSError,subprocess.SubprocessError):
                    raise ProviderError("local MusicGen failed") from None
                duration=validate_wav(temp)
                os.replace(temp,path)
            return Response({"path":str(path),"duration":duration,"cached":False,"commercial_use":False,"license":self.license_id})
