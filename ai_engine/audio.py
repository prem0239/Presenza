"""Optional local ECAPA research mode. Never grants account access."""
import base64
import io
import os
import wave
from functools import lru_cache

import numpy as np
from scipy.signal import resample_poly
from math import gcd

from .vision import MODELS, unit

VERSION = "ecapa-voxceleb16/v1"


def available():
    import importlib.util
    return (os.getenv("PRESENZA_VOICE") == "on" and (MODELS/"ecapa"/"hyperparams.yaml").is_file()
            and importlib.util.find_spec("speechbrain") is not None)


def samples(payload):
    try:
        with wave.open(io.BytesIO(base64.b64decode(payload,validate=True))) as f:
            sr,n = f.getframerate(),f.getnframes()
            if f.getnchannels()!=1 or f.getsampwidth()!=2 or not 8000<=sr<=96000 or not 2*sr<=n<=15*sr:
                raise ValueError("Use 2–15 seconds of mono 16-bit PCM speech.")
            x = np.frombuffer(f.readframes(n),dtype="<i2").astype(np.float32)/32768
            if x.size != n or np.mean(np.abs(x)>.99) > .02:
                raise ValueError("Recording truncated or clipped.")
    except (wave.Error, EOFError, ValueError) as exc:
        raise ValueError("Use 2–15 seconds of clear mono 16-bit PCM WAV speech.") from exc
    divisor = gcd(sr,16000)
    x = resample_poly(x-x.mean(),16000//divisor,sr//divisor)
    blocks = x[:len(x)//320*320].reshape(-1,320)
    rms = np.sqrt((blocks**2).mean(axis=1))
    selected = blocks[rms > max(.006, 1.8*np.percentile(rms,10))]
    if len(selected)<60:
        raise ValueError("Not enough clear speech. Pause briefly and record in a quiet room.")
    return selected.ravel()


@lru_cache(maxsize=1)
def model():
    from speechbrain.inference.speaker import EncoderClassifier
    return EncoderClassifier.from_hparams(source=str((MODELS/"ecapa").resolve()),
                                          savedir=str(MODELS/"voice-cache"),run_opts={"device":"cpu"})


def embed(payload):
    import torch
    with torch.inference_mode():
        return unit(model().encode_batch(torch.from_numpy(samples(payload)).unsqueeze(0))
                    .cpu().numpy().reshape(-1))
