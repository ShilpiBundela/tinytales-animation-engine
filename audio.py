"""Local, deterministic audio timeline and FFmpeg mixing."""
from pathlib import Path
import math

def validate_audio(tracks, duration):
    if not isinstance(tracks, list) or len(tracks) > 32:
        raise ValueError("audio must be a list of at most 32 tracks")
    for track in tracks:
        if not isinstance(track, dict) or track.get("kind") not in ("narration", "dialogue", "music"):
            raise ValueError("invalid audio track kind")
        path = track.get("path")
        if not isinstance(path, str) or not path or Path(path).is_absolute() or ".." in Path(path).parts:
            raise ValueError("audio path must be repository-relative")
        for key, default, low, high in (("start",0,0,duration),("volume",1,0,2),("offset",0,0,600)):
            v = track.get(key, default)
            if type(v) not in (int,float) or not math.isfinite(v) or not low <= v <= high:
                raise ValueError("invalid audio " + key)
        if track.get("start",0) >= duration:
            raise ValueError("audio starts outside scene")
        if "duration" in track:
            v = track["duration"]
            if type(v) not in (int,float) or not math.isfinite(v) or not 0 < v <= duration:
                raise ValueError("invalid audio duration")

def audio_arguments(tracks, root, duration):
    """Return extra inputs and output options; input zero is raw video."""
    validate_audio(tracks, duration)
    if not tracks:
        return [], ["-an"]
    inputs = []
    # Anchor amix to a continuous scene clock; delayed file inputs can
    # otherwise be consumed out of timeline order by the mixer.
    filters = [f'anullsrc=r=48000:cl=stereo,atrim=duration={duration}[clock]']
    labels = ['[clock]']
    root = Path(root).resolve()
    for i, track in enumerate(tracks, 1):
        path = (root / track["path"]).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError("audio asset missing or outside repository")
        inputs += ["-i", str(path)]
        start = track.get("start", 0)
        length = min(track.get("duration", duration), duration-start)
        offset = track.get("offset", 0)
        label = f"a{i}"
        # Construct leading silence explicitly, then concatenate decoded samples.
        # Avoid adelay timestamp behavior across FFmpeg versions.
        delay = round(start * 48000)
        total = round(duration * 48000)
        first = round(offset * 48000)
        count = min(round(length * 48000), total-delay)
        filters.append(f"[{i}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=start_sample={first}:end_sample={first+count},asetpts=N/SR/TB,volume={track.get('volume',1)},apad=whole_len={count},atrim=end_sample={count}[clip{i}]")
        if delay:
            filters.append(f"anullsrc=r=48000:cl=stereo,aformat=sample_fmts=fltp,atrim=end_sample={delay},asetpts=N/SR/TB[lead{i}]")
            filters.append(f"[lead{i}][clip{i}]concat=n=2:v=0:a=1,asetpts=N/SR/TB,apad=whole_len={total},atrim=end_sample={total}[{label}]")
        else:
            filters.append(f"[clip{i}]apad=whole_len={total},atrim=end_sample={total},asetpts=N/SR/TB[{label}]")
        labels.append(f"[{label}]")
    filters.append("".join(labels)+f"amix=inputs={len(labels)}:duration=first:normalize=0,alimiter=limit=0.95:latency=1,atrim=duration={duration}[mix]")
    return inputs, ["-filter_complex",";".join(filters),"-map","0:v:0","-map","[mix]","-c:a","aac","-b:a","192k"]
