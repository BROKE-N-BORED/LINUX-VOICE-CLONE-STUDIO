"""The real voice-cloning engine: Chatterbox-Nano (Resemble AI), local, $0.

Tested 2026-12-16 on CPU (see the engine research report): MIT code and
model, ungated (no account, no key), English, clones from a WAV clip with
no transcript needed, peak memory about 3.1 GB, slow on a weak CPU (tens of
seconds per sentence in that test). The upstream project was retired in
August 2026 and is unmaintained; the code stays MIT, so the exact tested
source is vendored in voice_clone/vendor/ (chatterbox + perth, with license
notices) instead of depending on git or on a PyPI package that may not carry
Nano. Every output carries Resemble's PerTh watermark.

Honest limits: this engine speaks typed words in a voice cloned from one
reference clip. It does not invent your habits, sayings, laughs or pain
reactions, and its reaction tags are NOT advertised here because nobody has
verified them by ear yet. Saved real reaction clips are the honest path.

The model is downloaded file by file from one pinned revision (never the
upstream from_pretrained, which also pulls an unneeded 1.06 GB file), each
file checked against its exact byte size, partial files resumed. After the
download everything runs offline.
"""
from __future__ import annotations

import importlib.util
import os
import re
import sys
import threading
import urllib.error
import urllib.request
import wave
from pathlib import Path

ENGINE_NAME = "Chatterbox-Nano (Resemble AI, MIT, local)"
MODEL_NAME = "chatterbox-nano"
MODEL_DOWNLOAD_SIZE = "about 1.9 GB, one time"
MODEL_URL = "https://huggingface.co/ResembleAI/chatterbox-nano"
MODEL_PRICE = "$0"

# Exact pinned revision tested in research; base + filename is the URL.
MODEL_BASE_URL = ("https://huggingface.co/ResembleAI/chatterbox-nano/resolve/"
                  "71ccd1d0081b430592cea481f4307e764e07bc64/")
MODEL_FILES = (
    ("t3_nano_v1.safetensors", 869899204),
    ("s3gen_meanflow.safetensors", 1064875036),
    ("ve.safetensors", 5695784),
    ("conds.pt", 169454),
    ("vocab.json", 999186),
    ("merges.txt", 456318),
    ("tokenizer_config.json", 3878),
    ("special_tokens_map.json", 470),
    ("added_tokens.json", 418),
)
MODEL_TOTAL_BYTES = 1942099748

# Installer contract: installer.py reads these three lists by AST. CPU torch
# MUST go first from its own index, or pip pulls the huge CUDA wheels. The
# rest are the exact versions the engine was tested with. numpy is pinned
# to 1.26.4 here and in the installer's core deps: the app alone once got
# numpy 2.5.5, the engine was tested on 1.26.4, and the app's audio code
# passes its tests on 1.26.4 too, so one pin serves both.
ENGINE_CPU_INDEX = "https://download.pytorch.org/whl/cpu"
ENGINE_CPU_DEPS = ["torch==2.6.0", "torchaudio==2.6.0"]
ENGINE_DEPS = ["numpy==1.26.4", "librosa==0.11.0", "s3tokenizer==0.3.0",
               "transformers==5.2.0", "diffusers==0.29.0", "conformer==0.3.2",
               "safetensors==0.5.3", "pyloudnorm==0.2.0", "omegaconf==2.4.0",
               "einops==0.8.2", "huggingface_hub==1.33.0", "pydub==0.25.1",
               "PyYAML==6.0.5", "setuptools<81"]

_DEP_MODULES = ("torch", "torchaudio", "librosa", "s3tokenizer",
                "transformers", "diffusers", "conformer", "safetensors",
                "pyloudnorm", "omegaconf", "einops", "huggingface_hub",
                "pydub", "yaml")
_VENDOR = Path(__file__).resolve().parent / "vendor"
_model = None
_model_ref = None
_lock = threading.Lock()


class EngineError(RuntimeError):
    """Plain-word engine failure the GUI can show as-is."""


class EngineCancelled(EngineError):
    """The user pressed Cancel. Not an error: the work stopped on
    purpose, finished download parts are kept, and nothing is half
    written as if it were done."""


def _check_cancel(cancel):
    if cancel is not None and cancel():
        raise EngineCancelled("Stopped. You pressed Cancel.")


def download_model(progress=None, cancel=None):
    """Download the 9 pinned files flat into the app data dir.

    Complete files (exact size) are skipped, partial .part files are resumed
    with a Range request, and a file only gets its real name after its exact
    byte size checks out - a half download never looks installed. `cancel`
    is a zero-arg callable checked between chunks; when it says stop, an
    EngineCancelled is raised and the partial .part file stays on disk so
    the next download picks up where this one left off."""
    _check_cancel(cancel)
    return _download_model(progress, cancel)


def model_dir():
    override = os.environ.get("VOICE_CLONE_ENGINE_DIR")
    if override:
        return Path(override).expanduser()
    from .store import data_dir
    return data_dir() / "engine" / "chatterbox-nano"


def _deps_present():
    if not (_VENDOR / "chatterbox" / "tts_turbo.py").exists():
        return False
    if not (_VENDOR / "perth" / "__init__.py").exists():
        return False
    return all(importlib.util.find_spec(m) is not None for m in _DEP_MODULES)


def _model_complete(folder=None):
    folder = folder or model_dir()
    return all((folder / name).exists()
               and (folder / name).stat().st_size == size
               for name, size in MODEL_FILES)


def engine_status():
    deps, model = _deps_present(), _model_complete()
    if deps and model:
        message = ("Voice engine is ready and works offline. It uses about "
                   "3 GB of memory while speaking and can take a minute or more "
                   "per sentence on a slow PC. Every file it makes "
                   "carries a hidden watermark.")
    elif not deps:
        message = ("The voice engine program parts are not installed. "
                   "Double-click the LINUX VOICE CLONE STUDIO installer again and it "
                   "will put them in (free, no account). Recording, My "
                   "Voice and My Sayings work either way.")
    else:
        message = ("Download the voice engine - free, no account. About "
                   "1.9 GB, one time; after that it works offline. It uses "
                   "about 3 GB of memory while speaking and can take a minute or more "
                   "per sentence on a slow PC.")
    return {"installed": bool(deps and model), "deps": deps,
            "model": model, "name": ENGINE_NAME,
            "model_name": MODEL_NAME, "download_size": MODEL_DOWNLOAD_SIZE,
            "url": MODEL_URL, "price": MODEL_PRICE, "message": message}


def _download_model(progress=None, cancel=None):
    folder = model_dir()
    folder.mkdir(parents=True, exist_ok=True)
    done = 0
    for i, (name, size) in enumerate(MODEL_FILES, 1):
        _check_cancel(cancel)
        final, part = folder / name, folder / (name + ".part")
        if final.exists() and final.stat().st_size == size:
            done += size
            continue
        if final.exists():
            final.unlink()  # wrong size: never trust it
        have = part.stat().st_size if part.exists() else 0
        if have > size:
            part.unlink(); have = 0
        if have < size:
            req = urllib.request.Request(MODEL_BASE_URL + name)
            if have:
                req.add_header("Range", f"bytes={have}-")
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    if have and getattr(r, "status", 200) != 206:
                        have = 0  # server ignored the resume; start over
                    with open(part, "ab" if have else "wb") as f:
                        while True:
                            _check_cancel(cancel)
                            chunk = r.read(1024 * 1024)
                            if not chunk:
                                break
                            f.write(chunk); have += len(chunk)
                            if progress:
                                progress(min(1.0, (done + have) / MODEL_TOTAL_BYTES),
                                         f"Downloading the voice engine: "
                                         f"{(done + have) / 1e9:.2f} of 1.94 GB "
                                         f"(part {i} of {len(MODEL_FILES)}). "
                                         f"Free, no account. You can leave "
                                         f"this window open and wait.")
            except (urllib.error.URLError, OSError, TimeoutError) as e:
                raise EngineError(
                    "The voice engine download stopped (internet problem). "
                    "What already downloaded is kept - click Download voice "
                    f"engine again and it picks up where it left off. ({e})")
        if not part.exists() or part.stat().st_size != size:
            got = part.stat().st_size if part.exists() else 0
            raise EngineError(
                f"One voice engine part came down the wrong size "
                f"({name}: {got} bytes, should be {size}). Click Download "
                f"voice engine again; finished parts are kept.")
        os.replace(part, final)
        done += size
    if progress:
        progress(1.0, "Voice engine downloaded. It works offline now.")


def split_sentences(text):
    """Sentence chunks for the engine, words never changed or dropped.
    A very long sentence is split further at commas so one call stays a
    reasonable size; joining the chunks gives the typed text back."""
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", text.strip()) if p.strip()]
    chunks = []
    for p in parts:
        while len(p) > 320:
            cut = max(p.rfind(c, 0, 320) for c in ",;:")
            if cut < 80:
                cut = p.rfind(" ", 0, 320)
            if cut < 80:
                break
            chunks.append(p[:cut + 1].strip())
            p = p[cut + 1:].strip()
        if p:
            chunks.append(p)
    return chunks


def _load_model():
    global _model
    if _model is None:
        if str(_VENDOR) not in sys.path:
            sys.path.insert(0, str(_VENDOR))  # vendored MIT source wins
        os.environ.setdefault("HF_HUB_OFFLINE", "1")  # offline after download
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        try:
            from chatterbox.tts_turbo import ChatterboxTurboTTS
            _model = ChatterboxTurboTTS.from_local(
                str(model_dir()), device="cpu", nano=True)
        except EngineError:
            raise
        except Exception as e:
            raise EngineError(f"The voice engine would not start: {e}")
    return _model


def generate(text, reference_wav, reference_transcript, out_wav, progress=None,
             cancel=None):
    """Speak exactly `text` in the voice of `reference_wav`.

    reference_transcript is unused by this engine (Chatterbox-Nano clones
    from the clip alone); it stays in the signature because the library
    keeps confirmed words for the later trained clone. `cancel` is a
    zero-arg callable checked before the engine starts and between
    sentences; a sentence already being spoken finishes, then the
    whole job stops with EngineCancelled and no output file is written."""
    del reference_transcript  # unused by this engine, see docstring
    text = (text or "").strip()
    if not text:
        raise EngineError("Type something first.")
    _check_cancel(cancel)  # Cancel pressed before it even starts
    reference_wav, out_wav = Path(reference_wav), Path(out_wav)
    if not _deps_present():
        raise EngineError(engine_status()["message"])
    if not _model_complete():
        raise EngineError("The voice engine is not downloaded yet. Click "
                          "Download voice engine first - about 1.9 GB, "
                          "free, no account, one time.")
    if not reference_wav.exists():
        raise EngineError("The reference clip is missing. Record a scene "
                          "of about 10 to 15 seconds first.")
    try:
        with wave.open(str(reference_wav), "rb") as w:
            seconds = w.getnframes() / float(w.getframerate())
        if seconds <= 5.0:
            raise EngineError("That reference clip is too short. The engine "
                              "needs more than 5 seconds of your voice - "
                              "about 10 to 15 is best.")
    except EngineError:
        raise
    except Exception:
        pass  # not plain PCM; the engine's own loader gets the final say
    chunks = split_sentences(text)
    _check_cancel(cancel)
    with _lock:  # one model, loaded once, one generation at a time
        global _model_ref
        if progress:
            progress(0.0, "Starting the voice engine. The first time can "
                          "take a little while; after that it stays ready.")
        model = _load_model()
        _check_cancel(cancel)
        try:
            import torch
            from . import audio
            ref_key = (str(reference_wav), reference_wav.stat().st_mtime)
            if _model_ref != ref_key:
                # Same settings as the tested audio_prompt_path call
                # (exaggeration 0.0), done once and reused per sentence.
                model.prepare_conditionals(str(reference_wav),
                                           exaggeration=0.0)
                _model_ref = ref_key
            pieces = []
            for i, chunk in enumerate(chunks, 1):
                _check_cancel(cancel)
                if progress:
                    progress((i - 1) / len(chunks),
                             f"Speaking sentence {i} of {len(chunks)}. "
                             f"This can take a minute or more per sentence "
                             f"on a slow PC - the window stays usable.")
                wav = model.generate(chunk)
                pieces.append(wav.reshape(1, -1))
                if i < len(chunks):
                    pieces.append(torch.zeros(1, int(model.sr * 0.2)))
            out_wav.parent.mkdir(parents=True, exist_ok=True)
            # Plain 16-bit PCM WAV (torchaudio would write float WAV,
            # which some players and Python's wave module refuse).
            audio.write_wav(out_wav,
                            torch.cat(pieces, dim=1)[0].cpu().numpy(),
                            model.sr)
        except EngineError:
            raise
        except Exception as e:
            _model_ref = None
            raise EngineError(f"The voice engine could not make that audio: {e}")
    if progress:
        progress(1.0, "Done.")
    return out_wav
