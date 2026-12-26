import json
import os
import sys
import tempfile
import unittest
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from voice_clone import audio, engine, scripts_data  # noqa: E402
from voice_clone.store import Store, pick_reference  # noqa: E402

RATE = 48000


def tone(seconds=2.0, hz=180, amp=0.5, silence=0.5, noise=0.0, seed=1):
    t = np.arange(int(RATE * seconds)) / RATE
    x = amp * np.sin(2 * np.pi * hz * t) * (0.7 + 0.3 * np.sin(2 * np.pi * 3 * t))
    pad = np.zeros(int(RATE * silence), dtype=np.float32)
    x = np.concatenate([pad, x.astype(np.float32), pad])
    if noise:
        x = x + np.random.default_rng(seed).normal(0, noise, len(x)).astype(np.float32)
    return x.astype(np.float32)


class Scripts(unittest.TestCase):
    def setUp(self):
        self.scenes = scripts_data.all_scenes()
        self.prompts = scripts_data.all_prompts()

    def test_pack1_is_a_fast_clone_pack(self):
        p1 = [s for s in self.scenes if s["pack"] == 1]
        self.assertTrue(20 <= len(p1) <= 24)
        for s in p1:
            self.assertTrue(28 <= len(s["line"].split()) <= 42, s)

    def test_total_minutes_and_unique_ids(self):
        self.assertGreaterEqual(scripts_data.estimated_minutes(), 40)
        ids = [s["id"] for s in self.scenes] + [p["id"] for p in self.prompts]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len({s["pack"] for s in self.scenes}), 5)

    def test_every_mood_and_context_covered(self):
        self.assertLessEqual(set(scripts_data.MOODS), {s["mood"] for s in self.scenes})
        contexts = {s["context"] for s in self.scenes}
        for c in ("explaining", "questions", "phone call", "teaching", "selling",
                  "apologizing", "instructions", "bad news"):
            self.assertIn(c, contexts)

    def test_numbers_dates_and_everyday_words(self):
        text = " ".join(s["line"] for s in self.scenes)
        for word in ("March fourteenth", "one hundred twenty five dollars",
                     "computer", "tools",
                     "dinner", "truck"):
            self.assertIn(word, text)

    def test_how_i_talk_is_unscripted(self):
        self.assertGreater(len(self.prompts), 60)
        self.assertTrue(all(p["line"] == "" and p["transcript"] == ""
                            for p in self.prompts))

    def test_reactions_and_acting_only(self):
        text = " ".join(p["situation"] for p in self.prompts).lower()
        for bit in ("stubbed your toe", "funny bone", "startled", "lottery",
                    "sigh", "groan", "thinking out loud", "forgot",
                    "best friend just got married", "had a baby", "graduated",
                    "clean and sober", "breakup"):
            self.assertIn(bit, text)
        pain = [p for p in self.prompts if "toe" in p["situation"]
                or "funny bone" in p["situation"] or "hot" in p["situation"]]
        self.assertTrue(all("do not actually hurt" in p["situation"] for p in pain))

    def test_sequences_grouped_1_2_3(self):
        seqs = {}
        for p in self.prompts:
            if p["sequence_id"]:
                seqs.setdefault(p["sequence_id"], []).append(p)
        self.assertGreaterEqual(len(seqs), 8)
        for sid, rows in seqs.items():
            self.assertEqual(sorted(r["level"] for r in rows), [1, 2, 3], sid)
        self.assertEqual({r["person"] for r in seqs["kid-kicking"]}, {"my kid"})

    def test_balance_not_mostly_angry(self):
        b = scripts_data.prompt_balance(); total = sum(b.values())
        print("\nHow I Talk balance:", b, "total", total)
        for v in b.values():
            self.assertGreaterEqual(v / total, 0.20)
        self.assertLessEqual(b["negative"] / total, 0.40)
        self.assertGreaterEqual(b["positive"], b["negative"])

    def test_life_moments_generic_people_only(self):
        life = [p for p in self.prompts if p["id"].startswith("life-")]
        self.assertTrue(all(p["person"] not in ("my kid", "my dog") for p in life))


class AudioPipeline(unittest.TestCase):
    def test_clean_take_passes_and_is_trimmed_and_leveled(self):
        x = tone(seconds=3, amp=0.25, silence=1.0)
        self.assertEqual(audio.analyze(x, RATE)["flags"], [])
        y = audio.clean(x, RATE)
        self.assertLess(len(y), len(x) - RATE)          # silence really trimmed
        self.assertAlmostEqual(audio.analyze(y, RATE)["rms"], 0.12, delta=0.035)

    def test_flags_each_trigger(self):
        self.assertIn("clipping", audio.analyze(tone(amp=1.0, silence=0.1), RATE)["flags"])
        self.assertIn("too quiet", audio.analyze(tone(amp=0.02), RATE)["flags"])
        self.assertIn("background noise",
                      audio.analyze(tone(amp=0.3, noise=0.09), RATE)["flags"])

    def test_high_pass_kills_low_rumble_keeps_voice(self):
        t = np.arange(RATE * 2) / RATE
        rumble = (0.5 * np.sin(2 * np.pi * 40 * t)).astype(np.float32)
        voice = (0.5 * np.sin(2 * np.pi * 180 * t)).astype(np.float32)
        self.assertLess(np.sqrt(np.mean(audio.high_pass(rumble, RATE)[RATE:] ** 2)),
                        0.35 * np.sqrt(np.mean(rumble ** 2)))
        self.assertGreater(np.sqrt(np.mean(audio.high_pass(voice, RATE)[RATE:] ** 2)),
                           0.8 * np.sqrt(np.mean(voice ** 2)))


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "data")
        self.scenes = scripts_data.all_scenes()

    def tearDown(self):
        self.tmp.cleanup()

    def _wav(self, name="take.wav", **kw):
        p = Path(self.tmp.name) / name
        audio.write_wav(p, tone(**kw), RATE)
        return p

    def test_raw_master_byte_for_byte_and_metadata(self):
        wav = self._wav(seconds=12, silence=0.3)
        clip = self.store.save_clip(wav, self.scenes[0], "words I really said", True)
        self.assertEqual((self.store.root / clip["raw_path"]).read_bytes(),
                         wav.read_bytes())
        self.assertEqual(clip["transcript"], "words I really said")  # edited wins
        for key in ("situation", "mood", "context", "person", "created_at",
                    "duration_raw", "duration_cleaned", "flags", "sample_rate"):
            self.assertIn(key, clip)
        self.assertEqual(Store(self.store.root).clips()[0]["id"], clip["id"])

    def test_sayings_start_empty_and_crud(self):
        self.assertEqual(self.store.sayings(), [])  # users add their own
        e = self.store.add_saying("test saying", "friend", "when testing", "joking")
        self.store.update_saying(e["id"], when="changed")
        self.assertEqual(self.store.sayings()[-1]["when"], "changed")
        self.assertTrue(self.store.delete_saying(e["id"]))
        self.assertEqual(Store(self.store.root).sayings(), [])

    def test_delete_and_redo(self):
        a = self.store.save_clip(self._wav("a.wav"), self.scenes[0], "a", True)
        b = self.store.replace_clip(a["id"], self._wav("b.wav", hz=200),
                                    self.scenes[0], "b", True)
        self.assertEqual([c["id"] for c in self.store.clips()], [b["id"]])
        self.assertTrue(self.store.delete_clip(b["id"]))
        self.assertEqual(self.store.clips(), [])

    def test_export_confirmed_only_with_sayings_reactions_sequences(self):
        prompts = {p["id"]: p for p in scripts_data.all_prompts()}
        good = self.store.save_clip(self._wav("g.wav", seconds=12, silence=0.2),
                                    self.scenes[0], "confirmed words", True)
        hidden = self.store.save_clip(self._wav("h.wav"), self.scenes[1],
                                      "unconfirmed words", False)
        react = self.store.save_clip(self._wav("r.wav", seconds=1, silence=0.1),
                                     prompts["react-01"], "[toe stub sound]", True)
        for n in (1, 2, 3):
            self.store.save_clip(self._wav(f"k{n}.wav", seconds=1.5, silence=0.1),
                                 prompts[f"kid-kicking-{n}"], f"level {n}", True)
        self.store.add_saying("my own saying", "my kid", "at home", "friendly")
        zpath = self.store.export_zip(Path(self.tmp.name) / "out.zip")
        with zipfile.ZipFile(zpath) as z:
            names = z.namelist()
            meta = json.loads(z.read("metadata.json"))
            sayings = json.loads(z.read("sayings.json"))
            self.assertIn("sayings.csv", names); self.assertIn("metadata.csv", names)
            self.assertIn(f"wavs/cleaned/{good['id']}.wav", names)
            self.assertIn(f"wavs/raw/{react['id']}.wav", names)
            self.assertNotIn(hidden["id"], " ".join(names))
        self.assertNotIn(hidden["id"], [c["id"] for c in meta])
        seq = [c for c in meta if c["sequence_id"] == "kid-kicking"]
        self.assertEqual(sorted(c["level"] for c in seq), [1, 2, 3])
        self.assertEqual(sayings[0]["saying"], "my own saying")
        folder = self.store.export_folder(Path(self.tmp.name) / "folder")
        self.assertTrue((folder / "transcripts.txt").exists())

    def test_reference_picks_mood_person_clean_and_never_reaction(self):
        def clip(cid, mood, person, dur, flags=(), kind="scene", ok=True):
            return {"id": cid, "mood": mood, "person": person,
                    "duration_cleaned": dur, "flags": list(flags), "kind": kind,
                    "transcript_confirmed": ok, "rms": 0.12, "situation": cid}
        clips = [clip("wrong-mood", "tired", "my kid", 12),
                 clip("right", "friendly", "my kid", 12),
                 clip("other-person", "friendly", "customer", 12),
                 clip("flagged", "friendly", "my kid", 12, ("clipping",)),
                 clip("laugh", "friendly", "my kid", 1, kind="reaction"),
                 clip("long-reaction", "friendly", "my kid", 12, kind="reaction"),
                 clip("unconfirmed", "friendly", "my kid", 12, ok=False)]
        best, why, flagged = pick_reference(clips, "friendly", "my kid")
        self.assertEqual(best["id"], "right"); self.assertIn("my kid", why)
        self.assertFalse(flagged)
        none, why, flagged = pick_reference([clips[4]], "friendly", "my kid")
        self.assertIsNone(none); self.assertIn("do not count", why)

    def test_reference_never_flagged_while_clean_exists(self):
        # Audit fix: a clipped clip that matches mood+person+duration
        # perfectly must still lose to any clean clip.
        def clip(cid, mood, person, dur, flags=()):
            return {"id": cid, "mood": mood, "person": person,
                    "duration_cleaned": dur, "flags": list(flags),
                    "kind": "scene", "transcript_confirmed": True,
                    "rms": 0.12, "situation": cid}
        perfect_but_clipped = clip("clipped", "friendly", "my kid", 12,
                                   ("clipping",))
        clean_other_mood = clip("clean", "tired", "customer", 12)
        best, _why, flagged = pick_reference(
            [perfect_but_clipped, clean_other_mood], "friendly", "my kid")
        self.assertEqual(best["id"], "clean"); self.assertFalse(flagged)
        # Only flagged clips exist: best of them, but flagged=True so the
        # app can warn hard and let the user choose.
        best, _why, flagged = pick_reference(
            [perfect_but_clipped], "friendly", "my kid")
        self.assertEqual(best["id"], "clipped"); self.assertTrue(flagged)

    def test_cleanup_matches_old_numbers_and_is_fast(self):
        # The FFT cleanup must give the same sound as the per-sample
        # loop it replaced, and beat that loop head-to-head on the same
        # machine at the same moment (an absolute seconds bound would
        # measure VM load, not the code).
        import math
        import time
        def old_high_pass(samples, rate, cutoff=70.0):
            w0 = 2 * math.pi * cutoff / rate
            alpha = math.sin(w0) / (2 * 0.7071); cos = math.cos(w0)
            b0, b1, b2 = (1 + cos) / 2, -(1 + cos), (1 + cos) / 2
            a0, a1, a2 = 1 + alpha, -2 * cos, 1 - alpha
            b0, b1, b2, a1, a2 = b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0
            x = np.asarray(samples, dtype=np.float64); y = np.zeros_like(x)
            x1 = x2 = y1 = y2 = 0.0
            for i, x0 in enumerate(x):
                y0 = b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
                y[i] = y0; x2, x1, y2, y1 = x1, x0, y1, y0
            return y.astype(np.float32)
        x = tone(seconds=6, amp=0.25, silence=0.3)
        start = time.time(); ref = old_high_pass(x, RATE); old_t = time.time() - start
        start = time.time(); new = audio.high_pass(x, RATE); new_t = time.time() - start
        self.assertLess(float(np.max(np.abs(new - ref))), 1e-4)
        self.assertLess(new_t, old_t / 2)
        y = audio.clean(tone(seconds=12, amp=0.25, silence=0.3), RATE)
        self.assertAlmostEqual(audio.analyze(y, RATE)["rms"], 0.12, delta=0.035)

    def test_engine_cancel_stops_download_and_generation(self):
        # Cancel before anything starts: no network, no model load.
        with self.assertRaises(engine.EngineCancelled):
            engine.download_model(cancel=lambda: True)
        with self.assertRaises(engine.EngineCancelled):
            engine.generate("hello there.", "x.wav", "hi", "y.wav",
                            cancel=lambda: True)
        # Not cancelled: the plain not-installed errors still rule.
        with self.assertRaises(engine.EngineError) as cm:
            engine.generate("hello there.", "x.wav", "hi", "y.wav",
                            cancel=lambda: False)
        self.assertNotIsInstance(cm.exception, engine.EngineCancelled)

    def test_engine_is_honest(self):
        empty = Path(self.tmp.name) / "no-engine"
        old_env = os.environ.get("VOICE_CLONE_ENGINE_DIR")
        os.environ["VOICE_CLONE_ENGINE_DIR"] = str(empty)
        try:
            st = engine.engine_status()
            self.assertFalse(st["installed"]); self.assertFalse(st["model"])
            self.assertEqual(st["price"], "$0")
            self.assertIn("Chatterbox-Nano", st["name"])
            with self.assertRaises(engine.EngineError):
                engine.generate("hi", "x.wav", "hi", "y.wav")
            # pinned files, exact sizes, no unneeded 1.06 GB s3gen
            self.assertEqual(len(engine.MODEL_FILES), 9)
            self.assertEqual(sum(n for _f, n in engine.MODEL_FILES),
                             engine.MODEL_TOTAL_BYTES)
            self.assertEqual(engine.MODEL_TOTAL_BYTES, 1942099748)
            self.assertIn("71ccd1d0081b430592cea481f4307e764e07bc64",
                          engine.MODEL_BASE_URL)
            self.assertNotIn("s3gen.safetensors",
                             [f for f, _n in engine.MODEL_FILES])
            # complete files are skipped: exact-size stand-ins, no network
            empty.mkdir(parents=True)
            for name, size in engine.MODEL_FILES:
                with open(empty / name, "wb") as f:
                    f.truncate(size)
            seen = []
            engine.download_model(lambda f, t: seen.append((f, t)))
            self.assertTrue(engine.engine_status()["model"])
            # typed words are never changed or dropped by chunking
            text = "Hey there, I finished it! Did you see the dog? We eat at six."
            self.assertEqual(" ".join(engine.split_sentences(text)), text)
            long = "word, " * 120 + "end."
            self.assertTrue(all(len(c) <= 340
                                for c in engine.split_sentences(long)))
            self.assertEqual(" ".join(engine.split_sentences(long)).split(),
                             long.split())
            # vendored MIT source + licenses are really in the app
            root = Path(__file__).resolve().parent.parent / "voice_clone/vendor"
            self.assertTrue((root / "chatterbox/tts_turbo.py").exists())
            self.assertTrue((root / "perth/__init__.py").exists())
            self.assertIn("MIT", (root / "LICENSE-chatterbox.txt").read_text())
            self.assertIn("MIT", (root / "LICENSE-perth.txt").read_text())
        finally:
            if old_env is None:
                os.environ.pop("VOICE_CLONE_ENGINE_DIR", None)
            else:
                os.environ["VOICE_CLONE_ENGINE_DIR"] = old_env


class InstallerLogic(unittest.TestCase):
    def test_desktop_and_deps_and_zip_bits(self):
        root = Path(__file__).resolve().parent.parent
        desk = (root / "Install-LINUX-VOICE-CLONE-STUDIO.desktop").read_text()
        self.assertIn("%k", desk); self.assertNotIn('\\"', desk)
        self.assertTrue((root / "install.sh").read_text().startswith("#!/bin/bash"))
        sys.path.insert(0, str(root))
        import build_zip, installer
        self.assertIn("numpy==1.26.4", installer.CORE_DEPS)
        self.assertTrue(any(d.startswith("PySide6>=") for d in installer.CORE_DEPS))
        self.assertIn("numpy==1.26.4", installer.engine_deps())
        cpu, index = installer.engine_cpu_deps()
        self.assertEqual(cpu, ["torch==2.6.0", "torchaudio==2.6.0"])
        self.assertEqual(index, "https://download.pytorch.org/whl/cpu")
        with tempfile.TemporaryDirectory() as td:
            out = build_zip.build(Path(td) / "v.zip")
            with zipfile.ZipFile(out) as z:
                modes = {i.filename: i.external_attr >> 16 for i in z.infolist()}
            self.assertTrue(all(m in (0o100755, 0o100644) for m in modes.values()))
            self.assertTrue(any(n.endswith(".desktop") and m == 0o100755
                                for n, m in modes.items()))

    def test_installer_progress_window_and_honest_disk_size(self):
        # Audit fix: the installer must never sit silent, and its size
        # text must match a real install (about 5 GB total, not 4.3).
        root = Path(__file__).resolve().parent.parent
        sys.path.insert(0, str(root))
        import installer
        src = (root / "installer.py").read_text()
        self.assertIn("class _ProgressWindow", src)
        self.assertIn("run_streaming", src)
        self.assertIn("about 5 GB total", installer.DISK_TEXT)
        self.assertNotIn("4.3 GB", src)
        self.assertNotIn("4.3 GB", (root / "README.md").read_text())
        # pip lines feed the window: a percent becomes a percent, any
        # other line becomes the detail text.
        seen = []
        class FakeProgress:
            def post(self, kind, value=""):
                seen.append((kind, value))
        old = installer._PROGRESS
        installer._PROGRESS = FakeProgress()
        try:
            installer._pip_line_to_progress(
                "Downloading torch-2.6.0.whl (50%)")
            installer._pip_line_to_progress("Installing collected packages")
        finally:
            installer._PROGRESS = old
        self.assertIn(("percent", 50.0), seen)
        self.assertTrue(any(k == "detail" and "Installing" in v
                            for k, v in seen))
        # Streaming runner returns the code and the full output.
        code, out = installer.run_streaming(
            [sys.executable, "-c", "print('hello progress')"])
        self.assertEqual(code, 0); self.assertIn("hello progress", out)


if __name__ == "__main__":
    unittest.main()
