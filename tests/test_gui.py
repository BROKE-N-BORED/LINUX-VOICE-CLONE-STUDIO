import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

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
            lambda progress: (progress(0.5, "half"), "result")[1],
            lambda f, t: got.append((f, t)), got.append, got.append))
        self.assertFalse(self.w.generate_btn.isEnabled())
        for _ in range(200):
            APP.processEvents()
            if "result" in got and self.w.generate_btn.isEnabled():
                break
            time.sleep(0.02)
        self.assertIn((0.5, "half"), got); self.assertIn("result", got)
        self.assertTrue(self.w.generate_btn.isEnabled())

    def test_all_screens_render(self):
        for i in range(3):
            self.w.tabs.setCurrentIndex(i); APP.processEvents()
            pix = self.w.grab()
            self.assertGreater(pix.width(), 800)
            self.assertFalse(pix.isNull())


if __name__ == "__main__":
    unittest.main()
