"""Import an explicitly trusted provider output into local video storage."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from time import monotonic
from urllib.parse import urlsplit
from providers import ProviderError

def import_clip(url, destination, *, allowed_hosts, timeout=60):
    parsed=urlsplit(url)
    if parsed.scheme!="https" or parsed.hostname not in allowed_hosts or parsed.username or parsed.password or parsed.port not in (None,443):
        raise ProviderError("unapproved video download host")
    destination=Path(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    deadline=monotonic()+timeout
    def run(args):
        remaining=deadline-monotonic()
        if remaining<=0:
            raise ProviderError("video import deadline exceeded")
        try:
            return subprocess.run(args,check=True,timeout=remaining,capture_output=True).stdout
        except (OSError,subprocess.SubprocessError):
            raise ProviderError("video import failed") from None
    with tempfile.TemporaryDirectory(dir=destination.parent) as d:
        raw=Path(d)/"raw.mp4"
        out=Path(d)/"normalized.mp4"
        # No redirects or provider credentials; trusted hosts must be configured by operator.
        run(["curl","--disable","--fail","--silent","--show-error","--proto","=https","--max-filesize","100000000","--output",str(raw),"--",url])
        if not 0<raw.stat().st_size<=100_000_000:
            raise ProviderError("invalid video size")
        meta=json.loads(run(["ffprobe","-v","error","-protocol_whitelist","file","-show_streams","-show_format","-of","json",str(raw)]))
        streams=[s for s in meta.get("streams",[]) if s.get("codec_type")=="video"]
        if not streams or not 0<float(meta["format"]["duration"])<=30 or not 0<streams[0]["width"]*streams[0]["height"]<=8_294_400:
            raise ProviderError("invalid video properties")
        run(["ffmpeg","-nostdin","-v","error","-protocol_whitelist","file","-i",str(raw),"-map","0:v:0","-an","-vf","scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,fps=24","-c:v","libx264","-pix_fmt","yuv420p",str(out)])
        os.replace(out,destination)
    return str(destination)
