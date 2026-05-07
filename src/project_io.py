from __future__ import annotations

import json
from pathlib import Path

from .models import Project


PROJECT_EXT = ".psrproj"


def save_project(project: Project, path: str | Path) -> None:
    target = Path(path)
    if target.suffix.lower() != PROJECT_EXT:
        target = target.with_suffix(PROJECT_EXT)
    target.write_text(json.dumps(project.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    project.project_path = str(target)


def load_project(path: str | Path) -> Project:
    source = Path(path)
    data = json.loads(source.read_text(encoding="utf-8"))
    project = Project.from_dict(data)
    project.project_path = str(source)
    return project


def missing_image_paths(project: Project) -> list[str]:
    return [item.path for item in project.items if not Path(item.path).exists()]
