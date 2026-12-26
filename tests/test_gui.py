import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402

from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402
from voice_clone.app import STYLE, MainWindow  # noqa: E402
from voice_clone.store import Store  # noqa: E402

APP = QApplication.instance() or QApplication([])
APP.setStyleSheet(STYLE)


class Gui(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.w = MainWindow(Store(Path(self.tmp.name) / "data"))
        self.w.show(); APP.processEvents()

    def tearDown(self):
        self.w.close(); self.tmp.cleanup()

    def test_three_screens_only_and_ampersand_escaped(self):
        self.assertEqual(self.w.tabs.count(), 3)
        self.assertEqual([self.w.tabs.tabText(i) for i in range(3)],
                         ["Record", "My Voice", "Type && Speak"])
        for b in self.w.findChildren(QPushButton):
            self.assertNotIn("&", b.text().replace("&&", ""), b.text())

    def test_nothing_selected_by_default(self):
        for c in (self.w.mic_combo, self.w.kind_combo, self.w.speak_mood,
                  self.w.speak_person, self.w.filter_mood, self.w.filter_context):
            self.assertEqual(c.currentIndex(), -1, c.placeholderText())
        self.assertFalse(self.w.confirm.isChecked())

    def test_scenes_and_how_i_talk_reachable(self):
        self.w.kind_combo.setCurrentIndex(0); APP.processEvents()
        self.assertTrue(self.w.line.text())
        self.assertEqual(self.w.transcript.toPlainText(), self.w.prompt["line"])
        self.w.kind_combo.setCurrentIndex(1); APP.processEvents()
        self.assertEqual(self.w.prompt["line"], "")
        self.assertEqual(self.w.transcript.toPlainText(), "")
        self.assertIn("your own words", self.w.line.text())

    def test_sayings_visible_and_engine_honest(self):
        self.assertEqual(self.w.saying_list.count(), 0)  # starts empty
        self.w.speak_text.setPlainText("Hello there.")
        self.w.speak_mood.setCurrentText("friendly")
        self.w._generate()
        self.assertIsNone(self.w.result_wav)
        self.assertIn("No usable reference", self.w.speak_status.text())
        # plain words, no fake; never start a real 1.9 GB download in tests
        from voice_clone import engine as _e
        if not _e.engine_status()["deps"]:
            self.w._download()
        text = self.w.engine_label.text()
        self.assertTrue("not installed" in text or "Download" in text, text)
        self.assertNotIn("[laugh]", text)  # tags unverified by ear, unadvertised

    def test_user_saying_click_to_insert(self):
        self.w.store.add_saying("my own saying", "my kid", "at home", "friendly")
        self.w.refresh_voice()
        self.w.speak_person.setCurrentText("my kid"); APP.processEvents()
        self.assertGreater(self.w.speak_sayings.count(), 0)
        self.w.speak_sayings.setCurrentRow(0); self.w._insert_saying()
        self.assertIn("my own saying", self.w.speak_text.toPlainText())

    def test_engine_work_runs_off_the_window_thread(self):
        import time
        got = []
        self.assertTrue(self.w._run_engine(
            lambda progress, cancel: (progress(0.5, "half"), "result")[1],
            lambda f, t: got.append((f, t)), got.append, got.append))
        self.assertFalse(self.w.generate_btn.isEnabled())
        for _ in range(200):
            APP.processEvents()
            if "result" in got and self.w.generate_btn.isEnabled():
                break
            time.sleep(0.02)
        self.assertIn((0.5, "half"), got); self.assertIn("result", got)
        self.assertTrue(self.w.generate_btn.isEnabled())

    def test_no_mic_says_no_mic_found_not_choose(self):
        # Audit fix: with zero microphones the words must say no
        # microphone was found and how to fix it, never "choose one".
        if self.w.devices:
            self.skipTest("this machine has a microphone")
        self.assertIn("No microphone was found", self.w.setup_status.text())
        self.w.kind_combo.setCurrentIndex(0); APP.processEvents()
        self.w._record_toggle()
        self.assertEqual(self.w.take_status.text(), self.w.NO_MIC_TEXT)
        self.assertNotIn("Choose your microphone", self.w.take_status.text())
        self.w._timed_check("noise")
        self.assertEqual(self.w.setup_status.text(), self.w.NO_MIC_TEXT)
        self.assertEqual(self.w.mic_combo.placeholderText(),
                         "No microphone found")

    def test_keep_runs_off_window_thread_with_working_bar(self):
        # Audit fix: Keep must not freeze the window; a busy bar shows
        # while the save runs on its worker thread.
        import time
        from voice_clone import audio
        self.w.kind_combo.setCurrentIndex(0); APP.processEvents()
        take = self.w.store.root / "take.wav"
        t = np.arange(48000 * 12) / 48000
        audio.write_wav(take, (0.25 * np.sin(2 * np.pi * 180 * t)).astype("float32"),
                        48000)
        self.w.take = take; self.w._take_flags = []
        self.w.transcript.setPlainText(self.w.prompt["line"])
        self.w.confirm.setChecked(True)
        self.w._keep()
        self.assertTrue(self.w.keep_bar.isVisible())  # working sign up
        self.assertFalse(self.w.keep_btn.isEnabled())
        for _ in range(600):
            APP.processEvents()
            if self.w.keep_btn.isEnabled() and len(self.w.store.clips()) == 1:
                break
            time.sleep(0.05)
        self.assertEqual(len(self.w.store.clips()), 1)
        self.assertFalse(self.w.keep_bar.isVisible())

    def test_flagged_take_needs_a_yes_before_keep(self):
        # Audit fix (reference half): a take with warnings asks first,
        # default No; "record it again" saves nothing.
        import voice_clone.app as app_mod
        from voice_clone import audio
        self.w.kind_combo.setCurrentIndex(0); APP.processEvents()
        take = self.w.store.root / "take.wav"
        t = np.arange(48000 * 2) / 48000
        audio.write_wav(take, (0.25 * np.sin(2 * np.pi * 180 * t)).astype("float32"),
                        48000)
        self.w.take = take; self.w._take_flags = ["clipping"]
        self.w.transcript.setPlainText(self.w.prompt["line"])
        self.w.confirm.setChecked(True)

        class FakeBox:
            Warning = 0
            AcceptRole = 0; RejectRole = 1
            def __init__(self, parent): self._btns = []; self._clicked = None
            def setIcon(self, i): pass
            def setWindowTitle(self, t): pass
            def setText(self, t): self.text = t
            def addButton(self, t, r):
                b = object(); self._btns.append(b); return b
            def setDefaultButton(self, b): self.default = b
            def buttons(self): return self._btns
            def exec(self): self._clicked = self._btns[1]  # Record it again
            def clickedButton(self): return self._clicked
        old = app_mod.QMessageBox
        app_mod.QMessageBox = FakeBox
        try:
            self.w._keep()
        finally:
            app_mod.QMessageBox = old
        self.assertEqual(self.w.store.clips(), [])
        self.assertIn("Not kept", self.w.take_status.text())

    def test_cancel_button_stops_engine_work(self):
        # Audit fix: Cancel stops the running job and the window goes
        # back to usable (buttons on, Cancel hidden).
        import time
        state = []
        # Route through the real EngineWorker cancel path: Cancel flips
        # the flag, the job raises EngineCancelled, UI must restore.
        started = self.w._run_engine(
            lambda progress, cancel: self._cancel_job(progress, cancel),
            lambda f, t: None, state.append, state.append,
            lambda: state.append("cancelled"))
        self.assertTrue(started)
        # The button lives on the Type and Speak tab; isHidden() is the
        # tab-independent check (isVisible needs the tab on screen).
        self.assertFalse(self.w.cancel_btn.isHidden())
        self.w._cancel_engine()
        for _ in range(300):
            APP.processEvents()
            if "cancelled" in state:
                break
            time.sleep(0.05)
        self.assertIn("cancelled", state)
        self.assertTrue(self.w.cancel_btn.isHidden())
        self.assertTrue(self.w.generate_btn.isEnabled())
        self.assertTrue(self.w.download_btn.isEnabled())

    def _cancel_job(self, progress, cancel):
        import time
        from voice_clone import engine
        for i in range(500):
            if cancel():
                raise engine.EngineCancelled("Stopped. You pressed Cancel.")
            progress(i / 500.0, "working")
            time.sleep(0.01)
        return "done"

    def test_flagged_reference_asks_before_generating(self):
        # Audit fix: when the only usable clip has warnings, Generate
        # asks first; a No means nothing is generated.
        from voice_clone import audio
        p = Path(self.tmp.name) / "clipped.wav"
        t = np.arange(48000 * 12) / 48000
        audio.write_wav(p, (1.0 * np.sin(2 * np.pi * 180 * t)).astype("float32"),
                        48000)
        self.w.kind_combo.setCurrentIndex(0); APP.processEvents()
        clip = self.w.store.save_clip(p, self.w.prompt, "words", True)
        self.assertIn("clipping", clip["flags"])
        self.w.speak_text.setPlainText("Hello there.")
        self.w.speak_mood.setCurrentText(self.w.prompt["mood"])
        APP.processEvents()
        self.assertTrue(self.w.reference_flagged)
        self.w._confirm_flagged_reference = lambda ref: False
        self.w._generate()
        self.assertIn("Not generated", self.w.speak_status.text())
        self.assertIsNone(self.w.result_wav)

    def test_all_screens_render(self):
        for i in range(3):
            self.w.tabs.setCurrentIndex(i); APP.processEvents()
            pix = self.w.grab()
            self.assertGreater(pix.width(), 800)
            self.assertFalse(pix.isNull())


if __name__ == "__main__":
    unittest.main()
