"""Build the repository index without running any skill code."""
import argparse
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
START = "<!-- skills:start -->"
END = "<!-- skills:end -->"


def read_skill(folder):
    path = folder / "SKILL.md"
    if folder.is_symlink() or path.is_symlink() or not path.is_file():
        raise ValueError(f"{path}: expected a regular SKILL.md")
    match = re.match(r"\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", path.read_text(encoding="utf8"), re.S)
    if not match:
        raise ValueError(f"{path}: missing YAML front matter")
    data = yaml.safe_load(match[1])
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected YAML mapping")
    name = folder.name
    if data.get("name") != name or len(name) > 64 or not re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", name):
        raise ValueError(f"{path}: name must match lowercase kebab-case folder")
    desc = data.get("description")
    version = data.get("version")
    if not isinstance(desc, str) or not desc.strip():
        raise ValueError(f"{path}: missing description")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", str(version)):
        raise ValueError(f"{path}: expected version X.Y.Z")
    meta = data.get("metadata", {})
    if not isinstance(meta, dict) or not isinstance(meta.get("hermes", {}), dict):
        raise ValueError(f"{path}: invalid metadata")
    tags = meta.get("hermes", {}).get("tags", [])
    if not isinstance(tags, list) or not all(isinstance(t, str) and t.strip() for t in tags):
        raise ValueError(f"{path}: expected list of tags")
    return dict(name=name, version=version, description=" ".join(desc.split()),
                tags=tags, path=path.relative_to(ROOT).as_posix())


def cell(value):
    return re.sub(r"([\\|`*_<>\[\]])", r"\\\1", " ".join(value.split()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    skills = [read_skill(p) for p in sorted((ROOT / "skills").iterdir())
              if p.is_dir() and not p.name.startswith(".")]
    rows = ["| Skill | 버전 | 설명 | 태그 |", "|---|---|---|---|"]
    for s in skills:
        rows.append(f"| [{s['name']}]({s['path']}) | {s['version']} | "
                    f"{cell(s['description'])} | {cell(', '.join(s['tags']))} |")
    readme = ROOT / "README.md"
    old = readme.read_text(encoding="utf8")
    if old.count(START) != 1 or old.count(END) != 1 or old.index(START) >= old.index(END):
        raise ValueError("README.md: invalid catalog markers")
    new = old.split(START)[0] + START + "\n" + "\n".join(rows) + "\n" + END + old.split(END)[1]
    outputs = {readme: new, ROOT / "catalog.json": json.dumps(skills, ensure_ascii=False, indent=2) + "\n"}
    for path, content in outputs.items():
        if args.check:
            if not path.exists() or path.read_text(encoding="utf8") != content:
                raise SystemExit(f"{path.name} outdated. Run python tools/catalog.py")
        else:
            path.write_text(content, encoding="utf8")
    print(f"{len(skills)} skills OK")


if __name__ == "__main__":
    main()
