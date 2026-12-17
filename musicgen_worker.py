"""Optional offline worker; install torch, transformers and scipy separately."""
import sys

def main():
    import torch
    from transformers import AutoProcessor, MusicgenForConditionalGeneration
    from scipy.io.wavfile import write
    import numpy as np
    model_path,output,seconds,seed=sys.argv[1:]
    torch.manual_seed(int(seed))
    processor=AutoProcessor.from_pretrained(model_path,local_files_only=True,trust_remote_code=False)
    model=MusicgenForConditionalGeneration.from_pretrained(model_path,local_files_only=True,trust_remote_code=False)
    model.eval()
    inputs=processor(text=[sys.stdin.read()],padding=True,return_tensors="pt")
    with torch.inference_mode():
        audio=model.generate(**inputs,max_new_tokens=int(seconds)*50,do_sample=True)
    samples=audio[0].detach().cpu().numpy().T
    write(output,model.config.audio_encoder.sampling_rate,(np.clip(samples,-1,1)*32767).astype(np.int16))

if __name__=="__main__":
    main()
