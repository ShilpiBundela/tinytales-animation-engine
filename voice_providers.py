"""Opt-in narration adapters producing validated, reusable PCM WAV assets."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.request
import urllib.error
import wave
from asset_lock import asset_lock
from providers import Response, ProviderError, money

def fetch_audio(url, headers, body, timeout):
    req=urllib.request.Request(url,data=json.dumps(body).encode(),headers={"Content-Type":"application/json",**headers},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=timeout) as response:
            raw=response.read(24_000_001)
        if len(raw)>24_000_000:
            raise ValueError()
        return raw
    except (OSError,ValueError,urllib.error.URLError):
        raise ProviderError("voice transport failed") from None

def validate_wav(path):
    try:
        with wave.open(str(path),"rb") as w:
            rate,frames=w.getframerate(),w.getnframes()
            if not 8000<=rate<=48000 or not 0<frames<=rate*600 or w.getnchannels() not in (1,2) or w.getsampwidth()!=2:
                raise ValueError()
            if len(w.readframes(frames))!=frames*w.getnchannels()*2:
                raise ValueError()
            return frames/rate
    except (OSError,EOFError,wave.Error,ValueError):
        raise ProviderError("invalid PCM WAV") from None

class VoiceProvider:
    def __init__(self,cache,voices,model,cost,*,enabled=False):
        self.cache=Path(cache)
        self.voices=dict(voices)
        self.model=model
        self.cost=money(cost)
        self.enabled=enabled

    def quote(self,request):
        return self.cost

    def generate(self,request,*,timeout,key):
        data=request.get("payload",request)
        text,voice=data.get("text"),data.get("voice")
        if not isinstance(text,str) or not text.strip() or len(text.encode())>8000 or not isinstance(voice,str) or voice not in self.voices:
            raise ProviderError("invalid narration text or voice")
        spec=[type(self).__name__,self.model,self.voices[voice],text,data.get("asset_revision","1")]
        digest=hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest()
        path=self.cache/(digest+".wav")
        try:
            duration=validate_wav(path)
            return Response({"path":str(path),"duration":duration,"voice":voice,"cached":True},0)
        except ProviderError:
            pass
        if not self.enabled:
            raise ProviderError("voice generation disabled")
        with asset_lock(path,timeout) as timeout:
            try:
                duration=validate_wav(path)
                return Response({"path":str(path),"duration":duration,"voice":voice,"cached":True},0)
            except ProviderError:
                pass
            self.cache.mkdir(parents=True,exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.cache) as d:
                temp=Path(d)/"voice.wav"
                self.synthesize(text,self.voices[voice],temp,timeout)
                duration=validate_wav(temp)
                os.replace(temp,path)
            return Response({"path":str(path),"duration":duration,"voice":voice,"cached":False},self.cost)

class ElevenLabs(VoiceProvider):
    def __init__(self,cache,voices,model,max_cost_micros,*,enabled=False,transport=fetch_audio):
        super().__init__(cache,voices,model,max_cost_micros,enabled=enabled)
        if not self.cost:
            raise ValueError("positive cost ceiling required")
        self.transport=transport

    def synthesize(self,text,voice,path,timeout):
        secret=os.environ.get("ELEVENLABS_API_KEY")
        if not secret or not re.fullmatch(r"[A-Za-z0-9_-]+",voice):
            raise ProviderError("missing credentials or invalid voice ID")
        raw=self.transport("https://api.elevenlabs.io/v1/text-to-speech/"+voice+"?output_format=pcm_24000",
            {"xi-api-key":secret,"Accept":"application/octet-stream"},
            {"text":text,"model_id":self.model},timeout)
        if not isinstance(raw,bytes) or not raw or len(raw)%2 or len(raw)>24_000_000:
            raise ProviderError("invalid PCM response")
        with wave.open(str(path),"wb") as w:
            w.setparams((1,2,24000,0,"NONE","not compressed"))
            w.writeframes(raw)

class Piper(VoiceProvider):
    def __init__(self,cache,voices,*,enabled=False,executable="piper",runner=subprocess.run,model_revision="1"):
        super().__init__(cache,voices,model_revision,0,enabled=enabled)
        self.executable=executable
        self.runner=runner

    def synthesize(self,text,voice,path,timeout):
        model=Path(voice)
        if not model.is_file():
            raise ProviderError("local Piper model missing")
        try:
            self.runner([self.executable,"--model",str(model),"--output_file",str(path)],
                        input=text.encode(),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                        check=True,timeout=timeout)
        except (OSError,subprocess.SubprocessError):
            raise ProviderError("local Piper synthesis failed") from None
