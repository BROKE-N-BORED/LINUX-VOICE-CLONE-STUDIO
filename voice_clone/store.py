"""Local library: clips, sayings, reference picking, dataset export.

Everything stays on this computer, under the XDG data dir
(~/.local/share/voice-clone by default; VOICE_CLONE_DATA_DIR overrides it,
which is how tests use a throwaway folder). Raw masters are copied
byte-for-byte and never edited; the cleaned copy sits beside them.
Metadata is plain JSON, tied to no engine.
"""
from __future__ import annotations

import csv
import io
import json
import os
import shutil
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from . import audio

FAST_CLONE_CLIPS = 20
LIBRARY_MINUTES = (30, 60)
# My Sayings starts empty: users add their own sayings and nicknames.


def data_dir():
    override = os.environ.get("VOICE_CLONE_DATA_DIR")
    if override:
        return Path(override).expanduser()
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg).expanduser() if xdg else Path.home() / ".local" / "share"
    return base / "voice-clone"


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, root=None):
        self.root = Path(root) if root else data_dir()
        (self.root / "clips" / "raw").mkdir(parents=True, exist_ok=True)
        (self.root / "clips" / "cleaned").mkdir(parents=True, exist_ok=True)
        self._clips_file = self.root / "clips.json"
        self._sayings_file = self.root / "sayings.json"
        if not self._sayings_file.exists():
            self._write(self._sayings_file, [])

    # -- plain JSON files, written whole via a temp file ----------------
    @staticmethod
    def _read(path):
        if not path.exists():
            return []
        return json.loads(path.read_text(encoding="utf-8"))

    @staticmethod
    def _write(path, data):
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False),
                       encoding="utf-8")
        os.replace(tmp, path)

    def clips(self):
        return self._read(self._clips_file)

    def sayings(self):
        return self._read(self._sayings_file)

    # -- clips ------------------------------------------------------------
    def save_clip(self, raw_wav, prompt, transcript, transcript_confirmed):
        raw_wav = Path(raw_wav)
        clip_id = uuid.uuid4().hex[:12]
        raw_rel = f"clips/raw/{clip_id}.wav"
        cleaned_rel = f"clips/cleaned/{clip_id}.wav"
        shutil.copyfile(raw_wav, self.root / raw_rel)  # byte-for-byte master
        samples, rate = audio.read_wav(raw_wav)
        before = audio.analyze(samples, rate)
        cleaned = audio.clean(samples, rate)
        audio.write_wav(self.root / cleaned_rel, cleaned, rate)
        after = audio.analyze(cleaned, rate)
        clip = {
            "id": clip_id, "prompt_id": prompt.get("id", ""),
            "kind": prompt.get("kind", "scene"), "pack": prompt.get("pack", 0),
            "mood": prompt.get("mood", ""), "context": prompt.get("context", ""),
            "category": prompt.get("context", ""),
            "person": prompt.get("person", "anyone"),
            "situation": prompt.get("situation", ""),
            "trigger": prompt.get("trigger", ""),
            "valence": prompt.get("valence", ""),
            "sequence_id": prompt.get("sequence_id", ""),
            "level": prompt.get("level"),
            "transcript": transcript,
            "transcript_confirmed": bool(transcript_confirmed),
            "created_at": _now(), "sample_rate": rate,
            "duration_raw": before["duration"],
            "duration_cleaned": after["duration"],
            "flags": before["flags"], "peak": before["peak"],
            "rms": after["rms"], "noise_rms": before["noise_rms"],
            "raw_path": raw_rel, "cleaned_path": cleaned_rel,
        }
        clips = self.clips(); clips.append(clip)
        self._write(self._clips_file, clips)
        return clip

    def delete_clip(self, clip_id):
        clips = self.clips()
        gone = [c for c in clips if c["id"] == clip_id]
        for c in gone:
            for key in ("raw_path", "cleaned_path"):
                (self.root / c[key]).unlink(missing_ok=True)
        self._write(self._clips_file, [c for c in clips if c["id"] != clip_id])
        return bool(gone)

    def replace_clip(self, old_id, raw_wav, prompt, transcript, confirmed):
        """Redo: the new take is saved first, then the old one goes, so a
        failure mid-redo never loses the only copy."""
        new = self.save_clip(raw_wav, prompt, transcript, confirmed)
        if old_id and old_id != new["id"]:
            self.delete_clip(old_id)
        return new

    def progress(self):
        clips = [c for c in self.clips() if c["transcript_confirmed"]]
        minutes = sum(c["duration_cleaned"] for c in clips) / 60.0
        return {"clips": len(clips), "minutes": round(minutes, 2),
                "fast_clone_target": FAST_CLONE_CLIPS,
                "library_minutes": LIBRARY_MINUTES}

    # -- sayings ------------------------------------------------------------
    def add_saying(self, saying, person, when="", mood="", clip_id=""):
        entry = {"id": uuid.uuid4().hex[:12], "saying": saying,
                 "person": person, "when": when, "mood": mood,
                 "clip_id": clip_id, "created_at": _now()}
        items = self.sayings(); items.append(entry)
        self._write(self._sayings_file, items)
        return entry

    def update_saying(self, saying_id, **fields):
        items = self.sayings()
        for e in items:
            if e["id"] == saying_id:
                e.update({k: v for k, v in fields.items()
                          if k in ("saying", "person", "when", "mood", "clip_id")})
        self._write(self._sayings_file, items)
        return next((e for e in items if e["id"] == saying_id), None)

    def delete_saying(self, saying_id):
        items = self.sayings()
        self._write(self._sayings_file, [e for e in items if e["id"] != saying_id])
        return len(items) != len(self.sayings())

    def sayings_for(self, person):
        return [e for e in self.sayings()
                if e["person"] in (person, "anyone")]

    # -- export -------------------------------------------------------------
    def _export_files(self):
        """(archive name, bytes) for the training dataset. Only clips whose
        transcript the user confirmed count as training data; unconfirmed
        clips are left out entirely rather than exported with wrong words."""
        clips = [c for c in self.clips() if c["transcript_confirmed"]]
        files = []
        for c in clips:
            for sub, key in (("wavs/raw", "raw_path"),
                             ("wavs/cleaned", "cleaned_path")):
                p = self.root / c[key]
                if p.exists():
                    files.append((f"{sub}/{c['id']}.wav", p.read_bytes()))
        files.append(("metadata.json",
                      json.dumps(clips, indent=2).encode()))
        files.append(("sayings.json",
                      json.dumps(self.sayings(), indent=2).encode()))
        files.append(("metadata.csv", _csv(clips, [
            "id", "prompt_id", "kind", "pack", "mood", "context", "person",
            "valence", "trigger", "sequence_id", "level", "situation",
            "transcript", "duration_cleaned", "sample_rate", "created_at"])))
        files.append(("sayings.csv", _csv(self.sayings(), [
            "id", "saying", "person", "when", "mood", "clip_id"])))
        files.append(("transcripts.txt", "\n".join(
            f"{c['id']}|{c['transcript']}" for c in clips).encode()))
        files.append(("README.txt", (
            "LINUX VOICE CLONE STUDIO labeled dataset.\n"
            "wavs/cleaned + wavs/raw, metadata.json/csv (mood, person, "
            "trigger, sequence and level per clip), transcripts.txt, and "
            "sayings.json/csv (how you talk, for a later conversational "
            "layer). Only confirmed transcripts are included.\n").encode()))
        return files

    def export_folder(self, dest):
        dest = Path(dest); dest.mkdir(parents=True, exist_ok=True)
        for name, data in self._export_files():
            p = dest / name; p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        return dest

    def export_zip(self, dest):
        dest = Path(dest); dest.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data in self._export_files():
                z.writestr(name, data)
        return dest


def _csv(rows, fields):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow({f: r.get(f, "") for f in fields})
    return buf.getvalue().encode()


def pick_reference(clips, mood, person=None):
    """Best 10-15 s voice reference, with a plain reason.

    Hard rules, with reasons: confirmed transcript only (the engine is
    told these are his exact words), and never a short reaction clip -
    a 1-second laugh or toe-stub is a saved real sound, not enough voice
    to clone from. A clip with warnings (clipped, too quiet, background
    noise) is never picked while a clean clip exists; if every usable
    clip has warnings, the best of them comes back with flagged=True so
    the app can warn hard and let the user choose before generating.
    Among real candidates: mood first, then the person he was talking
    to, then duration in range, no flags, clean level.
    Returns (clip, why, flagged)."""
    candidates = [c for c in clips if c.get("transcript_confirmed")
                  and c.get("duration_cleaned", 0) >= 6.0
                  and c.get("kind") != "reaction"]
    if not candidates:
        return None, ("No usable reference clip yet. Record a scene of "
                      "about 10 to 15 seconds and confirm the words first. "
                      "Short reaction clips do not count as a voice reference."), False
    clean = [c for c in candidates if not c.get("flags")]
    pool = clean if clean else candidates
    flagged = not clean
    def score(c):
        s, why = 0, []
        if mood and c["mood"] == mood:
            s += 50; why.append(f"same mood ({mood})")
        if person and c.get("person") == person:
            s += 30; why.append(f"recorded talking to {person}")
        d = c["duration_cleaned"]
        if 10 <= d <= 15:
            s += 25; why.append(f"{d:.0f} seconds, right in the 10-15 range")
        else:
            s -= min(20, abs(d - 12.5) * 2); why.append(f"{d:.0f} seconds")
        if not c.get("flags"):
            s += 20; why.append("clean take, no warnings")
        else:
            s -= 15 * len(c["flags"]); why.append("has warnings: " + ", ".join(c["flags"]))
        if 0.05 <= c.get("rms", 0) <= 0.25:
            s += 10; why.append("good level")
        return s, why
    best = max(pool, key=lambda c: score(c)[0])
    _, why = score(best)
    return best, (f"Using your clip '{best['situation']}' because it is "
                  + ", ".join(why) + "."), flagged
