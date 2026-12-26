"""LINUX VOICE CLONE STUDIO: one native Linux window, three screens.

Record (scenes + unscripted How I Talk), My Voice (clips + My Sayings),
Type & Speak. Nothing is selected for the user by default: microphone,
prompt kind, mood and who they are talking to all start unchosen.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtMultimedia import (QAudioFormat, QAudioOutput, QAudioSource,
                                  QMediaDevices, QMediaPlayer)
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog,
                               QDialogButtonBox, QFileDialog, QFormLayout,
                               QFrame, QGroupBox, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QMainWindow,
                               QMessageBox, QProgressBar, QPushButton,
                               QTabWidget, QTextEdit, QVBoxLayout, QWidget,
                               QLineEdit, QSplitter)

from . import audio, engine, scripts_data
from .store import Store, pick_reference

STYLE = """
QWidget { font-size: 14px; }
QGroupBox { font-weight: bold; border: 1px solid #b8b8b8; border-radius: 6px;
            margin-top: 10px; padding-top: 8px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
QPushButton { padding: 7px 14px; border-radius: 6px; border: 1px solid #8a8a8a; background: #f7f7f7; }
QPushButton:hover { background: #e8eef4; }
QLabel#big { font-size: 19px; font-weight: bold; }
QLabel#line { font-size: 17px; padding: 12px; background: #f2f2f2;
              border: 1px solid #cccccc; border-radius: 6px; }
QLabel#note { color: #444444; }
"""


def combo(items, placeholder):
    c = QComboBox(); c.addItems(items); c.setPlaceholderText(placeholder)
    c.setCurrentIndex(-1)  # select nothing by default, ever
    return c


def label(text, name="", wrap=True):
    w = QLabel(text); w.setWordWrap(wrap)
    if name:
        w.setObjectName(name)
    return w


def _to_mono(raw, fmt):
    kind = fmt.sampleFormat()
    F = QAudioFormat.SampleFormat
    if kind == F.Int16:
        x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif kind == F.Int32:
        x = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    elif kind == F.Float:
        x = np.frombuffer(raw, dtype="<f4").astype(np.float32)
    elif kind == F.UInt8:
        x = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128) / 128.0
    else:
        x = np.zeros(0, dtype=np.float32)
    ch = fmt.channelCount()
    if ch > 1 and len(x) >= ch:
        x = x[: len(x) // ch * ch].reshape(-1, ch).mean(axis=1)
    return np.asarray(x, dtype=np.float32)


class MicCapture(QObject):
    """Real microphone capture through QtMultimedia. Prefers 48 kHz mono
    16-bit; if the mic will not do that, uses the mic's own format and the
    saved metadata says what the sample rate really was."""
    level = Signal(float)

    def __init__(self):
        super().__init__()
        self.source = None; self.io = None; self.fmt = None
        self.chunks = []; self.keep = False

    def start(self, device, keep=False):
        self.stop()
        fmt = QAudioFormat()
        fmt.setSampleRate(48000); fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        if not device.isFormatSupported(fmt):
            fmt = device.preferredFormat()  # honest fallback, never faked
        self.fmt, self.keep, self.chunks = fmt, keep, []
        self.source = QAudioSource(device, fmt, self)
        self.io = self.source.start()
        if self.io is not None:
            self.io.readyRead.connect(self._read)
        return self.io is not None

    def _read(self):
        raw = bytes(self.io.readAll())
        if not raw:
            return
        if self.keep:
            self.chunks.append(raw)
        x = _to_mono(raw, self.fmt)
        if len(x):
            self.level.emit(float(np.max(np.abs(x))))

    def stop(self):
        if self.source is not None:
            if self.io is not None and self.keep:
                self.chunks.append(bytes(self.io.readAll()))
            self.source.stop(); self.source = None; self.io = None
        if self.keep and self.fmt is not None:
            x = _to_mono(b"".join(self.chunks), self.fmt)
            self.chunks, self.keep = [], False
            return x, self.fmt.sampleRate()
        return None


class EngineWorker(QObject):
    """Download / generate off the window thread, so the window never
    freezes during a 1.9 GB download or a slow CPU generation. Cancel is
    a plain flag the work checks between chunks and sentences; pressing
    it stops the job and the window goes back to usable."""
    progress = Signal(float, str)
    done = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def is_cancelled(self):
        return self._cancelled

    def run(self):
        try:
            self.done.emit(self.fn(lambda f, t: self.progress.emit(f, t),
                                   self.is_cancelled))
        except engine.EngineCancelled:
            self.cancelled.emit()
        except engine.EngineError as e:
            self.failed.emit(str(e))
        except Exception as e:  # never a silent dead button
            self.failed.emit(f"Something went wrong: {e}")


class KeepWorker(QObject):
    """Saving a clip (cleanup included) off the window thread, so Keep
    never freezes the window. The raw master copy and cleanup take real
    seconds on a slow PC; the window shows a working bar meanwhile."""
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            self.done.emit(self.fn())
        except Exception as e:  # never a silent dead button
            self.failed.emit(f"Something went wrong: {e}")


class SayingDialog(QDialog):
    def __init__(self, parent, entry=None):
        super().__init__(parent)
        self.setWindowTitle("My Sayings")
        e = entry or {}
        self.saying = QLineEdit(e.get("saying", ""))
        self.person = combo(scripts_data.PEOPLE, "Who do you say it to?")
        self.person.setEditable(True)
        if e.get("person"):
            self.person.setCurrentText(e["person"])
        self.when = QLineEdit(e.get("when", ""))
        self.mood = combo(scripts_data.MOODS, "Mood (if it has one)")
        if e.get("mood"):
            self.mood.setCurrentText(e["mood"])
        form = QFormLayout(self)
        form.addRow("What you say:", self.saying)
        form.addRow("Who you say it to:", self.person)
        form.addRow("When / what brings it out:", self.when)
        form.addRow("Mood:", self.mood)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values(self):
        return {"saying": self.saying.text().strip(),
                "person": self.person.currentText().strip() or "anyone",
                "when": self.when.text().strip(),
                "mood": self.mood.currentText().strip()}


class MainWindow(QMainWindow):
    def __init__(self, store=None):
        super().__init__()
        self.store = store or Store()
        self.setWindowTitle("LINUX VOICE CLONE STUDIO")
        self.resize(1180, 760)
        self.mic = MicCapture()
        self.mic.level.connect(self._on_level)
        self.player = QMediaPlayer(self)
        self.audio_out = QAudioOutput(self); self.player.setAudioOutput(self.audio_out)
        self.devices = QMediaDevices.audioInputs()
        self.prompts = []; self.index = 0; self.prompt = None
        self.take = None; self._take_flags = []; self.recording = False
        self.pending_redo_id = ""; self.pending_saying_id = ""
        self._collect = None; self.result_wav = None; self.reference = None
        self.reference_flagged = False
        self._engine_thread = None; self._engine_worker = None
        self._keep_thread = None; self._keep_worker = None
        self._keep_ctx = None; self._engine_callbacks = None
        self._flag_ok_ids = set()  # takes the user said to use despite warnings
        self.tabs = QTabWidget()
        self.tabs.addTab(self._record_screen(), "Record")
        self.tabs.addTab(self._voice_screen(), "My Voice")
        # && renders as one literal & (a bare & is a Qt mnemonic marker)
        self.tabs.addTab(self._speak_screen(), "Type && Speak")
        self.setCentralWidget(self.tabs)
        self.refresh_voice()
        # Mics come and go (USB, Bluetooth): keep the list honest.
        self._devices_watcher = QMediaDevices(self)
        self._devices_watcher.audioInputsChanged.connect(self._refresh_mics)
        self._refresh_mics()

    # ---------------------------------------------------------------- Record
    def _record_screen(self):
        page = QWidget(); v = QVBoxLayout(page)
        setup = QGroupBox("Setup check - same setup every time")
        sv = QVBoxLayout(setup)
        row = QHBoxLayout()
        self.mic_combo = combo([d.description() for d in self.devices],
                               "Choose your microphone")
        self.mic_combo.currentIndexChanged.connect(self._mic_chosen)
        self.meter = QProgressBar(); self.meter.setRange(0, 100)
        self.meter.setFormat("mic level"); self.meter.setMaximumWidth(220)
        refresh = QPushButton("Refresh mics")
        refresh.clicked.connect(self._refresh_mics)
        noise = QPushButton("Check room noise")
        noise.clicked.connect(lambda: self._timed_check("noise"))
        lvl = QPushButton("Check my level")
        lvl.clicked.connect(lambda: self._timed_check("level"))
        row.addWidget(self.mic_combo, 1); row.addWidget(self.meter)
        row.addWidget(refresh); row.addWidget(noise); row.addWidget(lvl)
        sv.addLayout(row)
        self.setup_status = label(
            "Pick your mic above, then talk: the bar should move when you speak. "
            "Use the same mic, the same chair, and about a hand's width between "
            "your mouth and the mic every time - that is what makes all the "
            "clips sound like one person. Room noise: stay quiet and click the "
            "button. Level: click it and talk like normal for a few seconds.", "note")
        sv.addWidget(self.setup_status); v.addWidget(setup)

        row = QHBoxLayout()
        self.kind_combo = combo(["Scenes - lines to read",
                                 "How I Talk - your own words, no line"],
                                "Start here: choose Scenes or How I Talk")
        self.kind_combo.currentIndexChanged.connect(self._kind_chosen)
        prev = QPushButton("Previous"); prev.clicked.connect(lambda: self._step(-1))
        nxt = QPushButton("Next"); nxt.clicked.connect(lambda: self._step(1))
        self.count_label = label("", "note")
        row.addWidget(self.kind_combo, 1); row.addWidget(prev)
        row.addWidget(nxt); row.addWidget(self.count_label); v.addLayout(row)

        self.situation = label("Choose Scenes or How I Talk above and your "
                               "first moment will show up here.", "big")
        self.meta = label("", "note")
        self.line = label("", "line"); self.line.setMinimumHeight(86)
        self.acting = label("", "note")
        v.addWidget(self.situation); v.addWidget(self.meta)
        v.addWidget(self.line); v.addWidget(self.acting)

        row = QHBoxLayout()
        self.record_btn = QPushButton("Record")
        self.record_btn.clicked.connect(self._record_toggle)
        self.listen_btn = QPushButton("Listen back")
        self.listen_btn.clicked.connect(lambda: self._play(self.take))
        self.take_status = label("Nothing recorded yet.", "note")
        row.addWidget(self.record_btn); row.addWidget(self.listen_btn)
        row.addWidget(self.take_status, 1); v.addLayout(row)

        v.addWidget(label("The exact words you said (fix this if you changed "
                          "any words; for a sound, write it plainly, like [laugh]):"))
        self.transcript = QTextEdit(); self.transcript.setMaximumHeight(68)
        v.addWidget(self.transcript)
        row = QHBoxLayout()
        self.confirm = QCheckBox("These are exactly the words I said")
        self.keep_btn = QPushButton("Keep this clip")
        self.keep_btn.clicked.connect(self._keep)
        redo = QPushButton("Redo this take"); redo.clicked.connect(self._discard_take)
        row.addWidget(self.confirm, 1); row.addWidget(redo); row.addWidget(self.keep_btn)
        v.addLayout(row)
        self.keep_bar = QProgressBar(); self.keep_bar.setRange(0, 0)
        self.keep_bar.setFormat("Saving your clip and cleaning the sound...")
        self.keep_bar.setVisible(False)
        v.addWidget(self.keep_bar)
        return page

    # ------------------------------------------------------------- microphones
    NO_MIC_TEXT = ("No microphone was found. Check that a mic is plugged in "
                   "or turned on, check it is not muted, then click "
                   "Refresh mics.")

    def _no_mic(self):
        return not self.devices

    def _refresh_mics(self):
        """Rebuild the mic list from what the computer sees right now.
        Nothing gets selected for the user; if the mic they had picked
        is still there, it stays picked."""
        current = self.mic_combo.currentText()
        self.devices = QMediaDevices.audioInputs()
        self.mic_combo.blockSignals(True)
        self.mic_combo.clear()
        self.mic_combo.addItems([d.description() for d in self.devices])
        self.mic_combo.setPlaceholderText(
            "No microphone found" if not self.devices
            else "Choose your microphone")
        idx = self.mic_combo.findText(current) if current else -1
        self.mic_combo.setCurrentIndex(idx)
        self.mic_combo.blockSignals(False)
        if not self.devices:
            self.setup_status.setText(self.NO_MIC_TEXT)
        elif idx >= 0:
            self._mic_chosen(idx)

    def _device(self):
        i = self.mic_combo.currentIndex()
        return self.devices[i] if 0 <= i < len(self.devices) else None

    def _mic_chosen(self, _i):
        d = self._device()
        if d and not self.recording:
            ok = self.mic.start(d, keep=False)
            self.setup_status.setText(
                "Mic is live. Talk like normal and watch the bar move, then "
                "run the two checks." if ok else
                "That mic would not start. Check it is plugged in and pick it again.")

    def _on_level(self, peak):
        self.meter.setValue(min(100, int(peak * 100)))
        if self._collect is not None:
            self._collect.append(peak)

    def _timed_check(self, which):
        if self._device() is None:
            self.setup_status.setText(
                self.NO_MIC_TEXT if self._no_mic() else
                "Choose your microphone first, up top.")
            return
        self._collect = []
        self.setup_status.setText("Stay quiet for 3 seconds..." if which == "noise"
                                  else "Talk like normal for 3 seconds...")
        QTimer.singleShot(3000, lambda: self._check_done(which))

    def _check_done(self, which):
        peaks, self._collect = self._collect or [], None
        top = max(peaks) if peaks else 0.0
        if which == "noise":
            text = ("Room is quiet enough. Good to record." if top < 0.05 else
                    "The room is loud right now (fan, TV, window, people). "
                    "Quiet what you can, then check again.")
        else:
            text = ("Too quiet. Move closer to the mic or raise its level in "
                    "your sound settings, then check again." if top < 0.08 else
                    "Too loud - that will clip. Move back a little or lower "
                    "the mic level." if top > 0.95 else
                    "Level is good. That distance is your spot - use it every time.")
        self.setup_status.setText(text)

    def _kind_chosen(self, i):
        if i < 0:
            return
        self.prompts = (scripts_data.all_scenes() if i == 0
                        else scripts_data.all_prompts())
        done = {c["prompt_id"] for c in self.store.clips()}
        self.index = next((n for n, p in enumerate(self.prompts)
                           if p["id"] not in done), 0)
        self._show_prompt()

    def _step(self, n):
        if self.prompts:
            self.index = max(0, min(len(self.prompts) - 1, self.index + n))
            self._show_prompt()

    def _show_prompt(self, prompt=None):
        self.prompt = prompt or self.prompts[self.index]
        p = self.prompt
        self.take = None; self._take_flags = []
        self.confirm.setChecked(False)
        self.take_status.setText("Nothing recorded yet.")
        self.situation.setText(p["situation"])
        bits = [p["mood"], p["context"], f"talking to: {p['person']}"]
        if p.get("pack"):
            bits.insert(0, f"Pack {p['pack']}")
        if p.get("sequence_id"):
            bits.append(f"sequence level {p['level']} of 3")
        self.meta.setText("  •  ".join(bits))
        if self.prompts and prompt is None:
            self.count_label.setText(f"{self.index + 1} of {len(self.prompts)}")
        if p["line"]:
            self.line.setText(p["line"])
            self.transcript.setPlainText(p["line"])
        else:
            self.line.setText("No line to read. Say what you would actually "
                              "say, in your own words.")
            self.transcript.setPlainText("")
        self.acting.setText(
            "Acting only - never actually hurt yourself for a clip. Your real "
            "words and sounds are the point." if p["kind"] == "reaction" else "")

    def _record_toggle(self):
        if self.recording:
            got = self.mic.stop(); self.recording = False
            self.record_btn.setText("Record")
            if self._device():
                self.mic.start(self._device(), keep=False)
            if not got or len(got[0]) == 0:
                self.take_status.setText("Nothing was recorded. Check the mic and try again.")
                return
            samples, rate = got
            self.take = self.store.root / "take.wav"
            audio.write_wav(self.take, samples, rate)
            info = audio.analyze(samples, rate)
            self._take_flags = list(info["flags"])
            warnings = " ".join(audio.FLAG_WORDS[f] for f in info["flags"])
            self.take_status.setText(
                f"Recorded {info['duration']:.1f} seconds at {rate} Hz. "
                + (warnings or "Sounds clean. Listen back, check the words, then Keep."))
            return
        if self.prompt is None:
            self.take_status.setText("Choose Scenes or How I Talk first.")
            return
        d = self._device()
        if d is None:
            self.take_status.setText(
                self.NO_MIC_TEXT if self._no_mic() else
                "Choose your microphone first, up top.")
            return
        if self.mic.start(d, keep=True):
            self.recording = True; self.record_btn.setText("Stop")
            self.take_status.setText("Recording... talk, then click Stop.")
        else:
            self.take_status.setText("That mic would not start recording.")

    def _discard_take(self):
        self.take = None; self._take_flags = []
        self.confirm.setChecked(False)
        self.take_status.setText("Take thrown away. Record it again when ready.")

    def _keep(self):
        words = self.transcript.toPlainText().strip()
        if self.take is None or self.prompt is None:
            self.take_status.setText("Record something first, then Keep it.")
            return
        if not words or not self.confirm.isChecked():
            self.take_status.setText(
                "Type the exact words you said and tick the box first. "
                "A clip never gets saved with words you did not confirm.")
            return
        if getattr(self, "_take_flags", None):
            # A take with warnings can be kept (it is still a real saved
            # sound), but the user hears the warning first and chooses.
            # Default is No: record it again.
            problems = ", ".join(self._take_flags)
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Warning)
            box.setWindowTitle("This take has problems")
            box.setText(f"This take has warnings: {problems}. It will "
                        "sound worse as your voice, and the program will "
                        "not use it as your voice reference while you "
                        "have a clean clip. Keep it anyway, or go back "
                        "and record it again?")
            keep_btn = box.addButton("Keep it anyway", QMessageBox.AcceptRole)
            box.addButton("Record it again", QMessageBox.RejectRole)
            box.setDefaultButton(box.buttons()[1])
            box.exec()
            if box.clickedButton() is not keep_btn:
                self.take_status.setText(
                    "Not kept. Record it again when ready - the take is "
                    "still here until you do.")
                return
            self._flag_ok_ids.add(str(self.take))
        # Save on a worker thread: the window stays usable and a busy
        # bar shows it is working. Snapshot everything the worker needs.
        # Results come back through MainWindow methods (not lambdas), so
        # Qt queues them onto the window thread - lambdas would run in
        # the worker thread and touch the window from the wrong thread.
        take, prompt = self.take, dict(self.prompt)
        redo_id, saying_id = self.pending_redo_id, self.pending_saying_id
        self.pending_redo_id = ""; self.pending_saying_id = ""
        self.keep_btn.setEnabled(False); self.keep_bar.setVisible(True)
        self.take_status.setText("Saving your clip and cleaning the sound...")
        def job():
            if redo_id:
                return self.store.replace_clip(redo_id, take, prompt, words, True)
            return self.store.save_clip(take, prompt, words, True)
        thread = QThread(self); worker = KeepWorker(job)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.done.connect(self._on_keep_done)
        worker.failed.connect(self._on_keep_failed)
        self._keep_thread, self._keep_worker = thread, worker
        self._keep_ctx = {"saying_id": saying_id, "redo_id": redo_id,
                          "saying_id_restore": saying_id}
        thread.start()

    def _keep_finish(self):
        self.keep_btn.setEnabled(True); self.keep_bar.setVisible(False)
        if self._keep_thread is not None:
            self._keep_thread.quit()

    def _on_keep_done(self, clip):
        self._keep_finish()
        ctx, self._keep_ctx = self._keep_ctx or {}, None
        if ctx.get("saying_id"):
            self.store.update_saying(ctx["saying_id"], clip_id=clip["id"])
        self.refresh_voice()
        self.take_status.setText(
            "Kept. Raw master saved untouched, cleaned copy beside it.")
        if self.prompts and self.index < len(self.prompts) - 1:
            self.index += 1; self._show_prompt()
            self.take_status.setText("Kept. Here is the next one.")

    def _on_keep_failed(self, message):
        self._keep_finish()
        ctx, self._keep_ctx = self._keep_ctx or {}, None
        self.pending_redo_id = ctx.get("redo_id", "")
        self.pending_saying_id = ctx.get("saying_id_restore", "")
        self.take_status.setText("That clip could not be saved: " + message)

    def _play(self, path):
        if path and Path(path).exists():
            self.player.setSource(QUrl.fromLocalFile(str(path))); self.player.play()

    # -------------------------------------------------------------- My Voice
    def _voice_screen(self):
        page = QWidget(); outer = QHBoxLayout(page)
        left = QWidget(); v = QVBoxLayout(left)
        self.progress_label = label("", "big")
        self.fast_bar = QProgressBar(); self.library_bar = QProgressBar()
        v.addWidget(self.progress_label)
        v.addWidget(label("Fast clone (about 20 clips):", "note")); v.addWidget(self.fast_bar)
        v.addWidget(label("Trained-clone library (30-60 minutes, built later - "
                          "not in this version):", "note")); v.addWidget(self.library_bar)
        row = QHBoxLayout()
        self.filter_mood = combo(scripts_data.MOODS, "All moods (pick to filter)")
        self.filter_context = combo(scripts_data.CONTEXTS, "All kinds (pick to filter)")
        clear = QPushButton("Clear filters")
        clear.clicked.connect(self._clear_filters)
        for c in (self.filter_mood, self.filter_context):
            c.currentIndexChanged.connect(lambda _i: self.refresh_voice())
        row.addWidget(self.filter_mood); row.addWidget(self.filter_context)
        row.addWidget(clear); v.addLayout(row)
        self.clip_list = QListWidget(); v.addWidget(self.clip_list, 1)
        row = QHBoxLayout()
        for text, fn in (("Hear it", self._play_clip), ("Redo", self._redo_clip),
                         ("Delete", self._delete_clip),
                         ("Export dataset folder", lambda: self._export("folder")),
                         ("Export dataset zip", lambda: self._export("zip"))):
            b = QPushButton(text); b.clicked.connect(fn); row.addWidget(b)
        v.addLayout(row)
        self.voice_status = label("", "note"); v.addWidget(self.voice_status)

        right = QGroupBox("My Sayings - how you talk")
        rv = QVBoxLayout(right)
        rv.addWidget(label("This starts empty. Click Add and put in your own "
                           "sayings and nicknames, who each one is for, and "
                           "when it comes out. Type any person you want - "
                           "only what you put here, the app invents none "
                           "of it.", "note"))
        self.saying_list = QListWidget(); rv.addWidget(self.saying_list, 1)
        row = QHBoxLayout()
        for text, fn in (("Add", self._add_saying), ("Edit", self._edit_saying),
                         ("Delete", self._delete_saying)):
            b = QPushButton(text); b.clicked.connect(fn); row.addWidget(b)
        rv.addLayout(row)
        rec = QPushButton("Record this saying")
        rec.clicked.connect(self._record_saying); rv.addWidget(rec)
        splitter = QSplitter(); splitter.addWidget(left); splitter.addWidget(right)
        splitter.setSizes([720, 380]); outer.addWidget(splitter)
        return page

    def _clear_filters(self):
        self.filter_mood.setCurrentIndex(-1); self.filter_context.setCurrentIndex(-1)
        self.refresh_voice()

    def refresh_voice(self):
        p = self.store.progress()
        self.progress_label.setText(
            f"{p['clips']} clips  •  {p['minutes']:.1f} minutes of your voice")
        self.fast_bar.setRange(0, p["fast_clone_target"])
        self.fast_bar.setValue(min(p["clips"], p["fast_clone_target"]))
        self.library_bar.setRange(0, 60)
        self.library_bar.setValue(min(60, int(p["minutes"])))
        mood, ctx = self.filter_mood.currentText(), self.filter_context.currentText()
        self.clip_list.clear()
        for c in self.store.clips():
            if (mood and c["mood"] != mood) or (ctx and c["context"] != ctx):
                continue
            extra = f" level {c['level']}/3" if c.get("level") else ""
            item = QListWidgetItem(
                f"{c['mood']} • {c['person']} • {c['duration_cleaned']:.0f}s{extra}"
                f" - {c['situation']}")
            item.setData(Qt.UserRole, c["id"]); self.clip_list.addItem(item)
        self.saying_list.clear()
        for e in self.store.sayings():
            item = QListWidgetItem(
                f"\"{e['saying']}\"  →  {e['person']}"
                + (f"\n{e['when']}" if e["when"] else "")
                + ("  (recorded)" if e["clip_id"] else ""))
            item.setData(Qt.UserRole, e["id"]); self.saying_list.addItem(item)
        if hasattr(self, "speak_person"):
            known = {self.speak_person.itemText(i)
                     for i in range(self.speak_person.count())}
            for e in self.store.sayings():
                if e["person"] and e["person"] not in known:
                    self.speak_person.addItem(e["person"]); known.add(e["person"])

    def _selected(self, widget, rows):
        item = widget.currentItem()
        return next((r for r in rows if item and r["id"] == item.data(Qt.UserRole)), None)

    def _play_clip(self):
        c = self._selected(self.clip_list, self.store.clips())
        if c:
            self._play(self.store.root / c["cleaned_path"])

    def _redo_clip(self):
        c = self._selected(self.clip_list, self.store.clips())
        if not c:
            self.voice_status.setText("Pick a clip first."); return
        prompts = scripts_data.all_scenes() + scripts_data.all_prompts()
        prompt = next((p for p in prompts if p["id"] == c["prompt_id"]), None) or {
            "id": c["prompt_id"], "kind": c["kind"], "pack": c["pack"],
            "mood": c["mood"], "context": c["context"], "person": c["person"],
            "situation": c["situation"], "line": "", "trigger": c["trigger"],
            "valence": c["valence"], "sequence_id": c["sequence_id"],
            "level": c["level"]}
        self.pending_redo_id = c["id"]; self.tabs.setCurrentIndex(0)
        self._show_prompt(prompt)
        self.take_status.setText("Redoing this clip. The old one stays until you Keep the new take.")

    def _delete_clip(self):
        c = self._selected(self.clip_list, self.store.clips())
        if c and QMessageBox.question(
                self, "Delete clip", "Delete this clip for good?") == QMessageBox.Yes:
            self.store.delete_clip(c["id"]); self.refresh_voice()

    def _export(self, kind):
        if kind == "folder":
            dest = QFileDialog.getExistingDirectory(self, "Export dataset folder")
            if dest:
                self.store.export_folder(Path(dest) / "linux-voice-clone-studio-dataset")
        else:
            dest, _ = QFileDialog.getSaveFileName(self, "Export dataset zip",
                                                  "linux-voice-clone-studio-dataset.zip", "Zip (*.zip)")
            if dest:
                self.store.export_zip(dest)
        if dest:
            self.voice_status.setText(f"Dataset exported to {dest} "
                                      "(confirmed clips, sayings and reactions included).")

    def _add_saying(self):
        d = SayingDialog(self)
        if d.exec() and d.values()["saying"]:
            self.store.add_saying(**d.values()); self.refresh_voice()

    def _edit_saying(self):
        e = self._selected(self.saying_list, self.store.sayings())
        if e:
            d = SayingDialog(self, e)
            if d.exec():
                self.store.update_saying(e["id"], **d.values()); self.refresh_voice()

    def _delete_saying(self):
        e = self._selected(self.saying_list, self.store.sayings())
        if e and QMessageBox.question(
                self, "Delete saying", "Delete this saying?") == QMessageBox.Yes:
            self.store.delete_saying(e["id"]); self.refresh_voice()

    def _record_saying(self):
        e = self._selected(self.saying_list, self.store.sayings())
        if not e:
            self.voice_status.setText("Pick a saying first."); return
        self.pending_saying_id = e["id"]; self.tabs.setCurrentIndex(0)
        self._show_prompt({
            "id": f"saying-{e['id']}", "kind": "saying", "pack": 0,
            "mood": e["mood"] or "normal", "context": "everyday",
            "person": e["person"], "situation": f"Say it like you really say it: {e['when'] or e['saying']}",
            "line": e["saying"], "trigger": e["when"], "valence": "",
            "sequence_id": "", "level": None})

    # ------------------------------------------------------------ Type/Speak
    def _speak_screen(self):
        page = QWidget(); v = QVBoxLayout(page)
        v.addWidget(label("Type what you want said, in your words. The app "
                          "never rewrites it and never invents your habits - "
                          "your saved sayings are below, one click to put in.", "note"))
        self.speak_text = QTextEdit(); self.speak_text.setMaximumHeight(96)
        self.speak_text.setPlaceholderText("Type here...")
        v.addWidget(self.speak_text)
        row = QHBoxLayout()
        self.speak_mood = combo(scripts_data.MOODS, "Choose a mood")
        self.speak_person = combo(scripts_data.PEOPLE, "Who are you talking to?")
        self.speak_person.setEditable(True)  # people the user adds themselves
        self.speak_mood.currentIndexChanged.connect(lambda _i: self._speak_changed())
        self.speak_person.currentTextChanged.connect(lambda _t: self._speak_changed())
        row.addWidget(self.speak_mood); row.addWidget(self.speak_person); v.addLayout(row)
        v.addWidget(label("Your sayings for that person (click one, then Insert):", "note"))
        self.speak_sayings = QListWidget(); self.speak_sayings.setMaximumHeight(86)
        self.speak_sayings.itemDoubleClicked.connect(lambda _i: self._insert_saying())
        v.addWidget(self.speak_sayings)
        row = QHBoxLayout()
        ins = QPushButton("Insert saying"); ins.clicked.connect(self._insert_saying)
        self.reference_label = label("Pick a mood and the app will show which "
                                     "of your clips it would use, and why.", "note")
        row.addWidget(ins); row.addWidget(self.reference_label, 1); v.addLayout(row)

        box = QGroupBox("Voice engine")
        bv = QVBoxLayout(box); st = engine.engine_status()
        self.engine_label = label(
            f"{st['name']}  •  download: {st['download_size']}  •  price: "
            f"{st['price']}\n{st['message']}")
        bv.addWidget(self.engine_label)
        self.engine_progress = QProgressBar(); self.engine_progress.setRange(0, 100)
        bv.addWidget(self.engine_progress)
        self.download_btn = QPushButton("Download voice engine")
        self.download_btn.clicked.connect(self._download)
        bv.addWidget(self.download_btn); v.addWidget(box)

        row = QHBoxLayout()
        self.generate_btn = gen = QPushButton("Generate"); gen.clicked.connect(self._generate)
        play = QPushButton("Play result"); play.clicked.connect(lambda: self._play(self.result_wav))
        save = QPushButton("Save WAV"); save.clicked.connect(self._save_result)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self._cancel_engine)
        self.cancel_btn.setVisible(False)
        row.addWidget(gen); row.addWidget(play); row.addWidget(save)
        row.addWidget(self.cancel_btn); v.addLayout(row)
        self.speak_status = label(
            "Real laughs and reactions come from your saved reaction clips in "
            "My Voice - this version does not claim an engine can fake them.", "note")
        v.addWidget(self.speak_status); v.addStretch(1)
        return page

    def _speak_changed(self):
        person = self.speak_person.currentText()
        self.speak_sayings.clear()
        if person:
            for e in self.store.sayings_for(person):
                item = QListWidgetItem(f"\"{e['saying']}\"  ({e['person']})")
                item.setData(Qt.UserRole, e["saying"])
                self.speak_sayings.addItem(item)
        mood = self.speak_mood.currentText()
        if mood:
            self.reference, why, self.reference_flagged = pick_reference(
                self.store.clips(), mood, person or None)
            if self.reference is not None and self.reference_flagged:
                why += (" Warning: this clip has problems ("
                        + ", ".join(self.reference.get("flags", []))
                        + "). The program will ask before speaking with it.")
            self.reference_label.setText(why)

    def _insert_saying(self):
        item = self.speak_sayings.currentItem()
        if item:
            self.speak_text.insertPlainText(item.data(Qt.UserRole) + " ")

    def _run_engine(self, fn, on_progress, on_done, on_failed, on_cancelled=None):
        if self._engine_thread is not None and self._engine_thread.isRunning():
            return False
        self.download_btn.setEnabled(False); self.generate_btn.setEnabled(False)
        self.cancel_btn.setVisible(True); self.cancel_btn.setEnabled(True)
        thread = QThread(self); worker = EngineWorker(fn)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        # Callbacks are stored, not connected: worker signals go to
        # MainWindow methods so Qt queues them onto the window thread.
        self._engine_callbacks = (on_done, on_failed, on_cancelled, on_progress)
        worker.progress.connect(self._on_engine_progress)
        worker.done.connect(self._on_engine_done)
        worker.failed.connect(self._on_engine_failed)
        worker.cancelled.connect(self._on_engine_cancelled)
        self._engine_thread, self._engine_worker = thread, worker
        thread.start()
        return True

    def _on_engine_progress(self, frac, text):
        callbacks = self._engine_callbacks
        if callbacks and callbacks[3]:
            callbacks[3](frac, text)

    def _engine_finish(self):
        self.download_btn.setEnabled(True); self.generate_btn.setEnabled(True)
        self.cancel_btn.setVisible(False)
        if self._engine_thread is not None:
            self._engine_thread.quit()

    def _on_engine_done(self, result):
        callbacks, self._engine_callbacks = self._engine_callbacks, None
        self._engine_finish()
        if callbacks and callbacks[0]:
            callbacks[0](result)

    def _on_engine_failed(self, message):
        callbacks, self._engine_callbacks = self._engine_callbacks, None
        self._engine_finish()
        if callbacks and callbacks[1]:
            callbacks[1](message)

    def _on_engine_cancelled(self):
        callbacks, self._engine_callbacks = self._engine_callbacks, None
        self._engine_finish()
        if callbacks and callbacks[2]:
            callbacks[2]()

    def _cancel_engine(self):
        if self._engine_worker is not None:
            self._engine_worker.cancel()
            self.cancel_btn.setEnabled(False)
            self.speak_status.setText(
                "Stopping... the part it is on right now finishes, then it stops.")

    def _download(self):
        st = engine.engine_status()
        if not st["deps"]:
            self.engine_label.setText(st["message"]); return
        if st["model"]:
            self.engine_progress.setValue(100)
            self.engine_label.setText(st["message"]); return
        self._run_engine(
            lambda progress, cancel: engine.download_model(progress, cancel),
            lambda f, text: (self.engine_progress.setValue(int(f * 100)),
                             self.engine_label.setText(text)),
            lambda _r: self.engine_label.setText(engine.engine_status()["message"]),
            lambda m: self.engine_label.setText(m),
            lambda: self.engine_label.setText(
                "Download stopped. What already downloaded is kept - click "
                "Download voice engine again and it picks up where it left off."))

    def _confirm_flagged_reference(self, ref):
        """Hard warning before speaking with a clip that has warnings.
        Default is No. Returns True only if the user picks Use it anyway."""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("This voice clip has problems")
        box.setText(
            "The only clip the program can use as your voice has warnings: "
            + ", ".join(ref.get("flags", []))
            + ". Speaking with it will sound worse. Record a clean scene "
              "of about 10 to 15 seconds for a better voice, or use this "
              "clip anyway?")
        use_btn = box.addButton("Use it anyway", QMessageBox.AcceptRole)
        box.addButton("Cancel", QMessageBox.RejectRole)
        box.setDefaultButton(box.buttons()[1])
        box.exec()
        return box.clickedButton() is use_btn

    def _generate(self):
        text = self.speak_text.toPlainText().strip()
        mood = self.speak_mood.currentText()
        if not text:
            self.speak_status.setText("Type something first."); return
        if not mood:
            self.speak_status.setText("Choose a mood first - nothing is picked for you."); return
        self.reference, why, self.reference_flagged = pick_reference(
            self.store.clips(), mood, self.speak_person.currentText() or None)
        self.reference_label.setText(why)
        if self.reference is None:
            self.speak_status.setText(why); return
        if self.reference_flagged and not self._confirm_flagged_reference(self.reference):
            self.speak_status.setText(
                "Not generated. Record a clean scene and it will use that one.")
            return
        out = self.store.root / "generated.wav"
        ref, words = (self.store.root / self.reference["cleaned_path"],
                      self.reference["transcript"])
        self.speak_status.setText(
            "Working. This can take a minute or more per sentence on a slow "
            "PC, and the first time the engine also has to start up. "
            "Cancel stops it between sentences.")
        def done(path):
            self.result_wav = path
            self.speak_status.setText("Done. Play it, or Save WAV where you want it.")
        def failed(message):
            self.result_wav = None; self.speak_status.setText(message)
        def cancelled():
            self.result_wav = None
            self.speak_status.setText(
                "Stopped. Nothing was made - type and Generate again when ready.")
        self._run_engine(
            lambda progress, cancel: engine.generate(text, ref, words, out,
                                                     progress=progress,
                                                     cancel=cancel),
            lambda f, t: (self.engine_progress.setValue(int(f * 100)),
                          self.speak_status.setText(t)),
            done, failed, cancelled)

    def closeEvent(self, event):
        # Never destroy a running worker thread with the window: ask
        # the engine job to stop, then wait briefly for both workers.
        if self._engine_worker is not None:
            self._engine_worker.cancel()
        for thread in (self._engine_thread, self._keep_thread):
            if thread is not None and thread.isRunning():
                thread.quit(); thread.wait(5000)
        super().closeEvent(event)

    def _save_result(self):
        if not self.result_wav or not Path(self.result_wav).exists():
            self.speak_status.setText("Nothing to save yet - generate something first.")
            return
        dest, _ = QFileDialog.getSaveFileName(self, "Save WAV", "my-voice.wav", "WAV (*.wav)")
        if dest:
            Path(dest).write_bytes(Path(self.result_wav).read_bytes())
            self.speak_status.setText(f"Saved to {dest}")


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("LINUX VOICE CLONE STUDIO")
    app.setStyleSheet(STYLE)
    window = MainWindow(); window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
