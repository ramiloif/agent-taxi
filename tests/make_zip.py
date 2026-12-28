"""Pack skills/agent-taxi into agent-taxi.zip, for uploading on claude.ai."""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
ZIP = ROOT / "agent-taxi.zip"


def skill_files():
    skip = {"__pycache__", "site"}
    paths = sorted(p for p in (SKILLS / "agent-taxi").rglob("*") if p.is_file() and not skip & set(p.parts))
    return {p.relative_to(SKILLS).as_posix(): p.read_bytes() for p in paths}


if __name__ == "__main__":
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in skill_files().items():
            archive.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), content, zipfile.ZIP_DEFLATED)
    print(f"✓ {ZIP.name}")
