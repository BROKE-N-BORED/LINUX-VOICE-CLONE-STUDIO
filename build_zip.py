"""Local install zip with real file-type bits (0o100755 / 0o100644), so
GUI extractors keep the installer and .desktop executable."""
import hashlib
import sys
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
INCLUDE = ["voice_clone", "installer.py", "install.sh",
           "Install-LINUX-VOICE-CLONE-STUDIO.desktop", "pyproject.toml", "README.md",
           "icon.png"]


def build(out):
    out = Path(out)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in INCLUDE:
            p = HERE / name
            for f in sorted(p.rglob("*")) if p.is_dir() else [p]:
                if not f.is_file() or "__pycache__" in f.parts:
                    continue
                info = zipfile.ZipInfo(
                    "LINUX-VOICE-CLONE-STUDIO/" + str(f.relative_to(HERE)),
                    date_time=time.localtime(f.stat().st_mtime)[:6])
                info.external_attr = (0o100755 if f.suffix in (".sh", ".desktop")
                                      else 0o100644) << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, f.read_bytes())
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        for i in z.infolist():
            assert (i.external_attr >> 16) in (0o100755, 0o100644), i.filename
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    out.with_suffix(out.suffix + ".sha256").write_text(f"{digest}  {out.name}\n")
    return out


if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else HERE / "LINUX-VOICE-CLONE-STUDIO-v1.0.0.zip"))
