#!/usr/bin/env python3
"""Build dist/strike.skill (a zip of skills/strike) for the Claude app and GitHub releases."""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for skill in sorted((ROOT / "skills").iterdir()):
    if not (skill / "SKILL.md").exists():
        continue
    out = ROOT / "dist" / f"{skill.name}.skill"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(skill.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts and f.name != ".DS_Store":
                z.write(f, Path(skill.name) / f.relative_to(skill))
    print(out, f"{out.stat().st_size // 1024} KB")
