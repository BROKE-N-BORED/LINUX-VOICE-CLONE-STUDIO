"""Click-only installer for LINUX VOICE CLONE STUDIO. No terminal for the user, ever.

Double-click Install-LINUX-VOICE-CLONE-STUDIO.desktop and this runs: copies the app to
~/.local/share/voice-clone-app, makes its own Python environment there,
installs the CORE dependencies (full PySide6 - microphone capture is in
QtMultimedia, which PySide6-Essentials does not carry - plus numpy, plus
whatever the voice engine later lists), verifies the install before it
claims success, and puts LINUX VOICE CLONE STUDIO in the menu with its icon.

Test hooks (never needed by the user): VOICE_CLONE_PREFIX, VOICE_CLONE_HOME,
VOICE_CLONE_NO_DIALOG=1, VOICE_CLONE_SKIP_DEPS=1.
"""
import ast
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# numpy pinned: the engine was tested on 1.26.4 and the app audio tests
# pass on it too, so one pin serves both (the app alone once got 2.5.5).
CORE_DEPS = ["PySide6>=6.6,<7", "numpy==1.26.4"]
# === ENGINE DEPS are read from voice_clone/engine.py by AST: ENGINE_DEPS
# === (regular packages), ENGINE_CPU_DEPS + ENGINE_CPU_INDEX (CPU torch,
# === which must install first from its own index or pip pulls CUDA). ===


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


def install():
    app_dir, skip = prefix(), os.environ.get("VOICE_CLONE_SKIP_DEPS") == "1"
    if not ensure_venv_support():
        say("LINUX VOICE CLONE STUDIO could not install: this computer is missing the "
            "free Python environment piece (python3-venv), and the password "
            "window did not complete. Nothing was changed.", error=True)
        return 1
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
        code, out = run([sys.executable, "-m", "venv", str(venv)])
        if code:
            say("LINUX VOICE CLONE STUDIO could not make its Python environment.\n\n" + out[-800:],
                error=True)
            return 1
    if not skip:
        say("Installing LINUX VOICE CLONE STUDIO. This downloads the free program parts "
            "by itself - about 2.3 GB on disk when done, no account, $0. "
            "The voice model itself (about 1.9 GB more) downloads later "
            "from one button inside the program, so plan on about 4.3 GB "
            "total. Click OK, then wait - on slow internet this can take "
            "a good while, and a window will tell you when it is done.")
        run([str(python), "-m", "pip", "install", "--upgrade", "pip"],
            timeout=600)
        cpu_deps, cpu_index = engine_cpu_deps()
        steps = []
        if cpu_deps and cpu_index:  # CPU torch first, never the CUDA wheels
            steps.append([str(python), "-m", "pip", "install",
                          "--index-url", cpu_index] + cpu_deps)
        steps.append([str(python), "-m", "pip", "install"]
                     + CORE_DEPS + engine_deps())
        for cmd in steps:
            code, out = run(cmd, timeout=3600)
            if code:
                say("LINUX VOICE CLONE STUDIO could not download its free pieces. Check "
                    "the internet connection and double-click the installer "
                    "again - finished downloads are kept.\n\n" + out[-800:],
                    error=True)
                return 1
    # Verify before claiming success: package presence is fatal (checked
    # without loading native libraries), a GUI library problem is a named
    # warning, because the packages can be right while a system lib is not.
    if not skip:
        code, out = run([str(python), "-c",
                         "import importlib.metadata as m; "
                         "print(m.version('PySide6'), m.version('numpy'), "
                         "m.version('torch'), m.version('torchaudio'), "
                         "m.version('librosa'), m.version('transformers'))"])
        if code:
            say("LINUX VOICE CLONE STUDIO installed its files but the check failed: the "
                "GUI toolkit, numpy or voice engine parts are not really there.\n\n" + out[-800:],
                error=True)
            return 1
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
    say("LINUX VOICE CLONE STUDIO is installed. Open your menu and click LINUX VOICE CLONE STUDIO."
        + warning)
    return 0


if __name__ == "__main__":
    raise SystemExit(install())
