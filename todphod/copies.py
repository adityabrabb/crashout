"""Throwaway copies of a project. The original is never touched."""
import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .project import Project

WINDOWS = os.name == 'nt'


@contextmanager
def copy_of(project: Project, extra: list[str]) -> Iterator[Path]:
    """A copy that is deleted afterwards, whatever happens."""
    folder = Path(tempfile.mkdtemp(prefix='todphod-'))
    links = []
    try:
        for name in project.files() + extra:
            source, target = project.folder / name, folder / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if source.is_dir():
                link(source, target)
                links.append(target)
            else:
                shutil.copy2(source, target)
        yield folder
    finally:
        # ----- first the links, so that nothing behind them is deleted
        for target in links:
            os.rmdir(target) if WINDOWS else os.unlink(target)
        shutil.rmtree(folder, ignore_errors=True)


def link(source: Path, target: Path) -> None:
    """Make a folder appear in two places."""
    if not WINDOWS:
        target.symlink_to(source, target_is_directory=True)
        return
    # ----- a junction needs no special rights, a symbolic link does
    subprocess.run(['cmd', '/c', 'mklink', '/J', str(target), str(source)],
                   check=True, capture_output=True)
