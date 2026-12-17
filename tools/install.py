"""Install only the TY skill files. Never merge with or overwrite an existing skill."""
import argparse
import shutil
from pathlib import Path


def install(parent):
    name = "ty-bilibili-studio"
    src = Path(__file__).resolve().parents[1] / "skills" / name
    dest = parent.expanduser().resolve() / name
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(f"已有同名 Skill，未覆盖 / Already exists: {dest}")
    dest.mkdir(parents=True)
    for item in ["SKILL.md", "VERSION", "defaults.json", "requirements.txt", "agents/openai.yaml",
                 "assets/submission.example.json", "assets/observed.example.json"]:
        (dest / item).parent.mkdir(exist_ok=True)
        shutil.copyfile(src / item, dest / item)
    for pattern in ("scripts/*.py", "references/*.md"):
        for source in src.glob(pattern):
            (dest / source.parent.name).mkdir(exist_ok=True)
            shutil.copyfile(source, dest / source.parent.name / source.name)
    return dest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skills-dir", type=Path, default=Path.home() / ".agents" / "skills")
    args = parser.parse_args()
    if args.skills_dir == parser.get_default("skills_dir"):
        previous = Path.home() / ".codex" / "skills" / "ty-bilibili-studio"
        if previous.exists():
            parser.error(f"检测到同名安装，未创建第二份 / Existing installation: {previous}")
    try:
        print("Installed:", install(args.skills_dir))
    except FileExistsError as err:
        parser.error(str(err))
