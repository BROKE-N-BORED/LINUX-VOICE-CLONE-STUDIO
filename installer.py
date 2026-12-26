"""Click-only installer for LINUX VOICE CLONE STUDIO. No terminal for the user, ever.

Double-click Install-LINUX-VOICE-CLONE-STUDIO.desktop and this runs: copies the app to
~/.local/share/voice-clone-app, makes its own Python environment there,
installs the CORE dependencies (full PySide6 - microphone capture is in
QtMultimedia, which PySide6-Essentials does not carry - plus numpy, plus
whatever the voice engine later lists), verifies the install before it
claims success, and puts LINUX VOICE CLONE STUDIO in the menu with its icon.

While it works, a progress window stays open: the current step in plain
words, a progress bar that keeps moving, and the last line of what the
installer is doing right now. It never sits silent - a person watching
it can always see it is still working (audit v1.0.0 fix: the old
installer showed one dialog, then nothing for the whole download).

Test hooks (never needed by the user): VOICE_CLONE_PREFIX, VOICE_CLONE_HOME,
VOICE_CLONE_NO_DIALOG=1, VOICE_CLONE_SKIP_DEPS=1.
"""
import ast
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
# numpy pinned: the engine was tested on 1.26.4 and the app audio tests
# pass on it too, so one pin serves both (the app alone once got 2.5.5).
CORE_DEPS = ["PySide6>=6.6,<7", "numpy==1.26.4"]
# === ENGINE DEPS are read from voice_clone/engine.py by AST: ENGINE_DEPS
# === (regular packages), ENGINE_CPU_DEPS + ENGINE_CPU_INDEX (CPU torch,
# === which must install first from its own index or pip pulls CUDA). ===

# Honest sizes, measured on a real install (audit v1.0.0): the program
# parts plus pip's own download cache came to about 2.9 GB, and the
# voice model is about 1.9 GB more, so plan on about 5 GB total.
DISK_TEXT = ("about 2.9 GB on disk for the program parts when done, no "
             "account, $0. The voice model itself (about 1.9 GB more) "
             "downloads later from one button inside the program, so "
             "plan on about 5 GB total.")


def _engine_const(name, default, source=HERE):
    try:
        tree = ast.parse((source / "voice_clone" / "engine.py").read_text())
        for node in tree.body:
            if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == name:
                return ast.literal_eval(node.value)
            if isinstance(node, ast.Assign) and any(
                    getattr(t, "id", "") == name for t in node.targets):
                return ast.literal_eval(node.value)
    except Exception:
        pass
    return default


def engine_deps(source=HERE):
    return list(_engine_const("ENGINE_DEPS", [], source))


def engine_cpu_deps(source=HERE):
    return list(_engine_const("ENGINE_CPU_DEPS", [], source)), \
        _engine_const("ENGINE_CPU_INDEX", "", source)


def home():
    return Path(os.environ.get("VOICE_CLONE_HOME") or Path.home())


def prefix():
    return Path(os.environ.get("VOICE_CLONE_PREFIX")
                or home() / ".local" / "share" / "voice-clone-app")


# ---------------------------------------------------------------------------
# Progress window. The install runs on a worker thread; this window is the
# only thing the user watches, and it updates the whole time: step text,
# a bar that keeps moving (real percent when pip reports one, a busy bar
# the rest of the time), and the latest line of installer output.
# tkinter ships with Python on Mint; if it truly is not there, the
# installer falls back to the old zenity/print path and still works.
# ---------------------------------------------------------------------------

class _ProgressWindow:
    def __init__(self):
        import tkinter
        self.tk = tkinter
        self.root = tkinter.Tk()
        self.root.title("LINUX VOICE CLONE STUDIO - installing")
        self.root.geometry("520x190")
        self.root.resizable(False, False)
        self.step = tkinter.StringVar(value="Getting ready...")
        self.detail = tkinter.StringVar(value="")
        tkinter.Label(self.root, textvariable=self.step, anchor="w",
                      font=("Sans", 12, "bold")).pack(fill="x", padx=16, pady=(14, 2))
        tkinter.Label(self.root, textvariable=self.detail, anchor="w",
                      wraplength=488, justify="left").pack(fill="x", padx=16)
        from tkinter import ttk
        self.bar = ttk.Progressbar(self.root, mode="indeterminate", length=488)
        self.bar.pack(padx=16, pady=(10, 4))
        self.bar.start(30)
        tkinter.Label(self.root, anchor="w", fg="#444444",
                      text="Keep this window open. Installing can take a while "
                           "on slow internet - it is still working while "
                           "this bar moves.").pack(fill="x", padx=16)
        self._queue = []
        self._lock = threading.Lock()
        self.done = threading.Event()
        self._pump()

    def _pump(self):
        if self.done.is_set():
            self.close()
            return
        with self._lock:
            items, self._queue = self._queue, []
        for kind, value in items:
            if kind == "step":
                self.step.set(value)
            elif kind == "detail":
                self.detail.set(value)
            elif kind == "busy":
                self.bar.config(mode="indeterminate"); self.bar.start(30)
            elif kind == "percent":
                self.bar.stop(); self.bar.config(mode="determinate",
                                                 maximum=100, value=value)
        self.root.after(120, self._pump)

    def post(self, kind, value=""):
        with self._lock:
            self._queue.append((kind, value))

    def close(self):
        try:
            self.root.destroy()
        except Exception:
            pass


_PROGRESS = None


def progress_step(text):
    """Say what step the installer is on, in the window and on stdout."""
    print(text, flush=True)
    if _PROGRESS is not None:
        _PROGRESS.post("step", text)


def progress_detail(text):
    if _PROGRESS is not None:
        _PROGRESS.post("detail", text)


_PIP_PCT = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%")


def _pip_line_to_progress(line):
    """Feed one pip output line into the progress window: a real percent
    when the line carries one, otherwise the line itself as the detail,
    so the window changes as long as pip is working."""
    m = _PIP_PCT.search(line)
    if m:
        pct = max(0.0, min(100.0, float(m.group(1))))
        if _PROGRESS is not None:
            _PROGRESS.post("percent", pct)
    text = " ".join(line.split())[:160]
    if text:
        progress_detail(text)


def say(text, error=False):
    print(text, flush=True)
    if os.environ.get("VOICE_CLONE_NO_DIALOG") == "1":
        return
    if shutil.which("zenity"):
        subprocess.run(["zenity", "--error" if error else "--info",
                        "--title=LINUX VOICE CLONE STUDIO", "--width=440", "--text=" + text])
        return
    try:
        import tkinter
        from tkinter import messagebox
        root = tkinter.Tk(); root.withdraw()
        (messagebox.showerror if error else messagebox.showinfo)("LINUX VOICE CLONE STUDIO", text)
        root.destroy()
    except Exception:
        log = home() / "linux-voice-clone-studio-install.txt"
        log.write_text(text + "\n")
        subprocess.run(["xdg-open", str(log)])


def run(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, text=True, **kw)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def run_streaming(cmd, timeout=None):
    """Run a long command, feeding its output lines to the progress
    window as they arrive. Returns (code, full output)."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, bufsize=1)
    out = []
    def feed():
        for line in proc.stdout:
            out.append(line)
            _pip_line_to_progress(line)
    t = threading.Thread(target=feed, daemon=True); t.start()
    try:
        code = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill(); proc.wait()
        t.join(timeout=5)
        return 1, "".join(out) + "\n(timed out)"
    t.join(timeout=10)
    return code, "".join(out)


def ensure_venv_support():
    code, _ = run([sys.executable, "-c", "import ensurepip, venv"])
    if code == 0:
        return True
    # One password window (GUI), never a terminal instruction.
    if shutil.which("pkexec") and shutil.which("apt-get"):
        code, _ = run(["pkexec", "apt-get", "install", "-y",
                       "python3-venv", "python3-pip"])
        return code == 0
    return False


def desktop_entry(app_dir, python):
    return ("[Desktop Entry]\nType=Application\nName=LINUX VOICE CLONE STUDIO\n"
            "Comment=Record your voice, keep your sayings, type and speak\n"
            f'Exec="{python}" -m voice_clone\nPath={app_dir}\n'
            f"Icon={app_dir / 'icon.png'}\nTerminal=false\n"
            "Categories=AudioVideo;Audio;\n")


def _install_steps():
    """The whole install, run on a worker thread when the progress
    window is up. Returns (exit_code, final_message, is_error)."""
    app_dir, skip = prefix(), os.environ.get("VOICE_CLONE_SKIP_DEPS") == "1"
    if not ensure_venv_support():
        return 1, ("LINUX VOICE CLONE STUDIO could not install: this computer is missing the "
                   "free Python environment piece (python3-venv), and the password "
                   "window did not complete. Nothing was changed."), True
    progress_step("Copying the program files...")
    app_dir.mkdir(parents=True, exist_ok=True)
    target = app_dir / "voice_clone"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(HERE / "voice_clone", target,
                    ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("icon.png", "README.md", "pyproject.toml"):
        if (HERE / name).exists():
            shutil.copyfile(HERE / name, app_dir / name)
    venv = app_dir / "venv"
    python = venv / "bin" / "python"
    if not python.exists():
        progress_step("Making the program's own Python environment...")
        code, out = run([sys.executable, "-m", "venv", str(venv)])
        if code:
            return 1, ("LINUX VOICE CLONE STUDIO could not make its Python environment.\n\n"
                       + out[-800:]), True
    if not skip:
        steps = [("Updating the installer tool...",
                  [str(python), "-m", "pip", "install", "--upgrade", "pip"])]
        cpu_deps, cpu_index = engine_cpu_deps()
        if cpu_deps and cpu_index:  # CPU torch first, never the CUDA wheels
            steps.append(("Downloading the voice engine parts (the big "
                          "download, about 1.3 GB)...",
                          [str(python), "-m", "pip", "install",
                           "--index-url", cpu_index] + cpu_deps))
        steps.append(("Downloading the program and voice parts...",
                      [str(python), "-m", "pip", "install"]
                      + CORE_DEPS + engine_deps()))
        for label, cmd in steps:
            progress_step(label)
            if _PROGRESS is not None:
                _PROGRESS.post("busy")
            code, out = run_streaming(cmd, timeout=3600)
            if code:
                return 1, ("LINUX VOICE CLONE STUDIO could not download its free pieces. Check "
                           "the internet connection and double-click the installer "
                           "again - finished downloads are kept.\n\n" + out[-800:]), True
    # Verify before claiming success: package presence is fatal (checked
    # without loading native libraries), a GUI library problem is a named
    # warning, because the packages can be right while a system lib is not.
    progress_step("Checking the install really works...")
    if not skip:
        code, out = run([str(python), "-c",
                         "import importlib.metadata as m; "
                         "print(m.version('PySide6'), m.version('numpy'), "
                         "m.version('torch'), m.version('torchaudio'), "
                         "m.version('librosa'), m.version('transformers'))"])
        if code:
            return 1, ("LINUX VOICE CLONE STUDIO installed its files but the check failed: the "
                       "GUI toolkit, numpy or voice engine parts are not really there.\n\n"
                       + out[-800:]), True
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
        code, gui_out = run([str(python), "-c",
                             "from PySide6.QtWidgets import QApplication; "
                             "from PySide6.QtMultimedia import QAudioSource; "
                             "import voice_clone.app; print('ok')"],
                            cwd=app_dir, env=env)
        warning = "" if code == 0 else (
            "\n\nWarning: the program files are in, but the window check "
            "said:\n" + gui_out[-500:])
    else:
        warning = ""
    apps = home() / ".local" / "share" / "applications"
    apps.mkdir(parents=True, exist_ok=True)
    entry = apps / "linux-voice-clone-studio.desktop"
    entry.write_text(desktop_entry(app_dir, python))
    entry.chmod(0o755)
    return 0, ("LINUX VOICE CLONE STUDIO is installed. Open your menu and click "
               "LINUX VOICE CLONE STUDIO." + warning), False


def install():
    """With a display: progress window up front, work on a thread, final
    message in the window's place. Headless/test runs keep the plain
    path (stdout + optional zenity dialogs, as before)."""
    global _PROGRESS
    use_window = (os.environ.get("VOICE_CLONE_NO_DIALOG") != "1"
                  and bool(os.environ.get("DISPLAY")))
    if use_window:
        try:
            _PROGRESS = _ProgressWindow()
        except Exception:
            _PROGRESS = None
    if _PROGRESS is None:
        code, text, error = _install_steps()
        say(text, error=error)
        return code
    result = {}
    def work():
        try:
            result["r"] = _install_steps()
        except Exception as e:  # never die silent behind the window
            result["r"] = (1, f"LINUX VOICE CLONE STUDIO could not install: {e}", True)
        _PROGRESS.done.set()
    threading.Thread(target=work, daemon=True).start()
    intro = ("Installing LINUX VOICE CLONE STUDIO. This downloads the free "
             "program parts by itself - " + DISK_TEXT + " The window "
             "stays open and shows each step while it works.")
    progress_step("Installing LINUX VOICE CLONE STUDIO...")
    progress_detail(intro)
    _PROGRESS.root.mainloop()
    if "r" not in result:
        return 1  # window closed by hand before it finished
    code, text, error = result["r"]
    say(text, error=error)
    return code


if __name__ == "__main__":
    raise SystemExit(install())
