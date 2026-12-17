"""Validate scene configuration before allocating rendering resources."""
import math
from audio import validate_audio

def number(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}")

def validate_scene(config):
    if not isinstance(config, dict):
        raise ValueError("Scene must be an object")
    if "video" in config:
        if not isinstance(config["video"],str) or not config["video"] or config.get("layers") or "background" in config:
            raise ValueError("video scene requires a local clip and no background or layers")
    elif not isinstance(config.get("background"), str) or not config["background"]:
        raise ValueError("background must be a nonempty path")
    for key, default, low, high in (("width",1280,2,3840),("height",720,2,2160),("fps",24,1,60)):
        value = config.get(key, default)
        number(value,key,low,high)
        if type(value) is not int or (key != "fps" and value % 2):
            raise ValueError(f"Invalid integer dimension or rate: {key}")
    number(config.get("duration"),"duration",0.1,600)
    if round(config["duration"]*config.get("fps",24)) < 2:
        raise ValueError("At least two frames required")
    number(config.get("zoom",1.06),"zoom",1,4)
    validate_audio(config.get('audio', []), round(config['duration']*config.get('fps',24))/config.get('fps',24))
    layers = config.get("layers",[])
    if not isinstance(layers,list):
        raise ValueError("layers must be a list")
    for layer in layers:
        if not isinstance(layer,dict) or not isinstance(layer.get("image"),str) or not layer["image"]:
            raise ValueError("Each layer requires an image path")
        for key in ("x","y"):
            number(layer.get(key),key,0,1)
            number(layer.get("end_"+key,layer[key]),"end_"+key,0,1)
        number(layer.get("height"),"height",0.01,1)
        motion = layer.get("motion", {})
        if not isinstance(motion, dict):
            raise ValueError("motion must be an object")
        for key, default, low, high in (("period",2,0.1,60),("bounce",0,0,0.5),("breathing",0,0,0.25),("rotation",0,0,180),("blink_interval",4,0.2,60),("blink_duration",0.15,0.01,1)):
            number(motion.get(key,default),key,low,high)
        if motion.get("blink_duration",0.15) >= motion.get("blink_interval",4):
            raise ValueError("blink duration must be shorter than interval")
        if "blink_image" in layer and (not isinstance(layer["blink_image"],str) or not layer["blink_image"]):
            raise ValueError("blink_image must be a nonempty path")
