"""Seed a throwaway library with generated (not real-voice) clips and grab
all three screens offscreen, so a person can actually look at them."""
import os, sys
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
from PySide6.QtWidgets import QApplication
from voice_clone import audio, scripts_data
from voice_clone.app import STYLE, MainWindow
from voice_clone.store import Store

ROOT = Path(__file__).resolve().parent.parent
data = ROOT / "screenshot-data"
store = Store(data)
if not store.clips():
    rate = 48000
    scenes = scripts_data.all_scenes()
    prompts = {p["id"]: p for p in scripts_data.all_prompts()}
    picks = [(scenes[1], 12), (scenes[3], 11), (scenes[14], 12),
             (scenes[15], 10), (prompts["kid-kicking-3"], 3),
             (prompts["winning-3"], 4)]
    for i, (p, secs) in enumerate(picks):
        t = np.arange(rate * secs) / rate
        x = (0.45 * np.sin(2*np.pi*(150+20*i)*t) * (0.7+0.3*np.sin(2*np.pi*3*t))).astype(np.float32)
        x = x * ((t % 2.0) < 1.6)  # speech-like pauses
        x = np.concatenate([np.zeros(rate//3, np.float32), x, np.zeros(rate//3, np.float32)])
        wav = data / f"seed{i}.wav"; audio.write_wav(wav, x, rate)
        store.save_clip(wav, p, p["line"] or "[sample clip for the screenshot]", True)
app = QApplication([]); app.setStyleSheet(STYLE)
w = MainWindow(store); w.resize(1180, 760); w.show(); app.processEvents()
w.kind_combo.setCurrentIndex(1)   # How I Talk, your own words
# show the toe-stub reaction so acting-only wording is visible
w.index = next(i for i,p in enumerate(w.prompts) if p["id"]=="react-01"); w._show_prompt()
for i, name in enumerate(["record", "my-voice", "type-and-speak"]):
    if i == 2:
        w.speak_text.setPlainText("Hey, I finished the first version and it works.")
        w.speak_mood.setCurrentText("friendly"); w.speak_person.setCurrentText("my kid")
    w.tabs.setCurrentIndex(i); app.processEvents()
    out = ROOT / f"screenshot-{name}.png"; w.grab().save(str(out)); print(out)
