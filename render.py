import argparse, json, shutil, subprocess
from scene_validation import validate_scene
from motion import pose, blinking
from audio import audio_arguments
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent

def render(config, output):
    validate_scene(config)
    if not shutil.which('ffmpeg'):
        raise SystemExit('Install FFmpeg first: brew install ffmpeg')
    w,h,fps = config.get('width',1280),config.get('height',720),config.get('fps',24)
    frames = round(config['duration']*fps)
    zoom = config.get('zoom',1.06)
    if frames < 2 or zoom < 1: raise ValueError('Invalid duration or zoom')
    if "video" in config:
        clip=(ROOT/config["video"]).resolve()
        if not clip.is_relative_to(ROOT) or not clip.is_file() or clip==output.resolve():
            raise ValueError("video must be a local repository clip distinct from output")
        output.parent.mkdir(parents=True,exist_ok=True)
        inputs,options=audio_arguments(config.get("audio",[]),ROOT,frames/fps)
        vf=f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,fps={fps},tpad=stop_mode=clone:stop_duration={frames/fps}"
        subprocess.run(["ffmpeg","-nostdin","-y","-v","error","-protocol_whitelist","file","-i",str(clip)]+inputs+options+["-map","0:v:0","-vf",vf,"-t",str(frames/fps),"-c:v","libx264","-pix_fmt","yuv420p",str(output)],check=True,timeout=900)
        return
    bg = Image.open(ROOT/config['background']).convert('RGB')
    # Preserve aspect ratio; center crop only as needed.
    from PIL import ImageOps
    bg = ImageOps.fit(bg,(w*2,h*2),method=Image.Resampling.LANCZOS)
    layers=[]
    for layer in config.get('layers',[]):
        sprite=Image.open(ROOT/layer['image']).convert('RGBA')
        sh=round(layer['height']*h*2)
        sprite=sprite.resize((round(sprite.width*sh/sprite.height),sh),Image.Resampling.LANCZOS)
        alternate = None
        if layer.get("blink_image"):
            alternate = Image.open(ROOT/layer["blink_image"]).convert("RGBA").resize(sprite.size,Image.Resampling.LANCZOS)
        layers.append((layer,sprite,alternate))
    output.parent.mkdir(parents=True,exist_ok=True)
    inputs, audio_options = audio_arguments(config.get('audio', []), ROOT, frames/fps)
    cmd=['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r',str(fps),'-i','-'] + inputs + audio_options + ['-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(output)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as p:
        for i in range(frames):
            t=i/(frames-1); ease=t*t*(3-2*t)
            scene=bg.copy()
            for layer,sprite,alternate in layers:
                x=layer['x']+(layer.get('end_x',layer['x'])-layer['x'])*ease
                y=layer['y']+(layer.get('end_y',layer['y'])-layer['y'])*ease
                motion = layer.get("motion", {})
                dy, scale, angle = pose(motion, i/fps)
                current = alternate if alternate is not None and blinking(motion,i/fps) else sprite
                if scale != 1:
                    current = current.resize((max(1,round(current.width*scale)),max(1,round(current.height*scale))),Image.Resampling.LANCZOS)
                if angle:
                    current = current.rotate(angle,Image.Resampling.BICUBIC,expand=True)
                scene.paste(current,(round(x*w*2-current.width/2),round((y+dy)*h*2-current.height)),current)
            z=1+(zoom-1)*ease
            cw,ch=w*2/z,h*2/z
            frame=scene.resize((w,h),Image.Resampling.LANCZOS,box=((w*2-cw)/2,(h*2-ch)/2,(w*2+cw)/2,(h*2+ch)/2))
            p.stdin.write(frame.tobytes())
        p.stdin.close()
        if p.wait(): raise RuntimeError('FFmpeg failed')
    print(output)

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--scene',default='scene.json'); parser.add_argument('--output',default='output/opening.mp4'); args=parser.parse_args()
    render(json.loads((ROOT/args.scene).read_text()),ROOT/args.output)
