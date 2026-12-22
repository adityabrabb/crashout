"""Asks git about the project: its files, and what changed in it."""
import subprocess
from pathlib import Path

DEPENDENCIES = {'node_modules', '.venv', 'venv', 'vendor', 'Pods'}


class Project:
    """The project that is going to be broken, but only in copies."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        # ----- a project can be one folder of a larger repository
        self.inside = self.git('rev-parse', '--show-prefix').strip()
        self.folder = Path(self.git('rev-parse', '--show-toplevel').strip())

    def git(self, *args: str) -> str:
        """What git says. Fails with git's own words."""
        done = subprocess.run(
            ['git', '-c', 'core.quotePath=false', '-C', str(self.folder),
             *args], capture_output=True)
        if done.returncode:
            words = done.stderr.decode('utf-8', 'replace').strip()
            raise ValueError(words or f'git {args[0]} found nothing')
        return done.stdout.decode('utf-8', 'surrogateescape')

    def files(self) -> list[str]:
        """Every file that belongs to the project, saved or not."""
        listed = self.git('ls-files', '-z', '--cached', '--others',
                          '--exclude-standard').split('\0')
        return [name for name in listed
                if name and (self.folder / name).is_file()]

    def dependencies(self) -> list[str]:
        """Installed packages. Too large to copy, so copies link to them."""
        ignored = self.git('ls-files', '-z', '--others', '--ignored',
                           '--exclude-standard', '--directory').split('\0')
        return [name.rstrip('/') for name in ignored if name.endswith('/')
                and name.rstrip('/').rsplit('/', 1)[-1] in DEPENDENCIES]

    def since(self, mark: str | None) -> tuple[str, str]:
        """Where the change begins: the commit, and how to call it."""
        if mark:
            start = self.git('rev-parse', '--verify', f'{mark}^{{commit}}')
            try:
                # ----- what others did on "main" since then is not yours
                start = self.git('merge-base', mark, 'HEAD')
            except ValueError:
                # ----- two histories that never met: compare the files
                pass
            return start.strip(), mark
        if self.git('diff', '--name-only', 'HEAD').strip():
            return 'HEAD', 'the last commit'
        return 'HEAD~1', 'the commit before the last'

    def diff(self, since: str) -> str:
        """Everything that changed, in the smallest pieces git knows."""
        return self.git('diff', '--no-color', '--no-ext-diff', '--no-renames',
                        '--no-textconv', '--unified=0', since)
