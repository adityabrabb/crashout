"""The ways to break a project: undo a change, or swap a few lines."""
import re
from dataclasses import dataclass
from pathlib import Path

SHOWN = 56
# ----- undoing a test or a sentence in the manual breaks nothing
NOT_CODE = re.compile(
    r'(^|/)(tests?|specs?|__tests__|docs?|fixtures)/|(^|/)test_[^/]*$'
    r'|[._](test|spec)\.\w+$|\.(md|txt|rst|lock|svg)$|(^|/)LICENSE'
    r'|package-lock\.json$|pnpm-lock\.yaml$|go\.sum$|\.gitignore$', re.I)
COMMENT = re.compile(r'^(//|/\*|\*|# |#$|#!|--|<!--|"""|\'\'\')')
HUNK = re.compile(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@.*\n', re.M)
LINE = re.compile(rb'[^\n]*\n|[^\n]+')


@dataclass
class Undo:
    """Takes one piece of a change back."""
    title: str
    path: str
    first: int
    count: int
    old: list[str]

    def apply(self, folder: Path) -> None:
        """Put the old lines where the new ones are."""
        file = folder / self.path
        lines = LINE.findall(file.read_bytes()) if file.is_file() else []
        lines[self.first:self.first + self.count] = [
            f'{line}\n'.encode('utf-8', 'surrogateescape')
            for line in self.old]
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b''.join(lines))


@dataclass
class Swap:
    """Puts other lines in the place of some lines of a file."""
    title: str
    path: str
    old: str
    new: str

    def apply(self, folder: Path) -> None:
        """Swap the lines. They must be in the file exactly once."""
        file = folder / self.path
        if not file.is_file():
            raise ValueError(f'"{self.title}": there is no {self.path}')
        text = file.read_bytes().decode('utf-8')
        old, new = self.old, self.new
        if '\r\n' in text:
            old, new = (part.replace('\n', '\r\n') for part in (old, new))
        count = text.count(old)
        if not old or count != 1:
            raise ValueError(f'"{self.title}": these lines are {count} times '
                             f'in {self.path}, not once')
        file.write_bytes(text.replace(old, new).encode('utf-8'))


def undoes(diff: str) -> list[Undo]:
    """One breakage for each piece of code that a change touched."""
    found = []
    for part in re.split(r'^(?=diff --git )', diff, flags=re.M):
        first = HUNK.search(part)
        if not first:
            continue
        names = re.findall(r'^(?:---|\+\+\+) (?:[ab]/)?(.+?)\t?$',
                           part[:first.start()], re.M)
        path = names[-1] if names[-1] != '/dev/null' else names[0]
        if NOT_CODE.search(path):
            continue
        hunks = list(HUNK.finditer(part))
        ends = [hunk.start() for hunk in hunks[1:]] + [len(part)]
        for hunk, end in zip(hunks, ends):
            lines = part[hunk.end():end].split('\n')
            old = [line[1:] for line in lines if line.startswith('-')]
            new = [line[1:] for line in lines if line.startswith('+')]
            # ----- git counts from 1, but gives the line before a gap
            start = int(hunk[1]) - (hunk[2] != '0')
            found += pieces(path, start, old, new)
    return found


def pieces(path: str, start: int, old: list[str], new: list[str],
           ) -> list[Undo]:
    """Cut one change at its blank lines, so that nothing hides in it."""
    found = []
    was_code = any(map(is_code, old))
    for at, lines in paragraphs(new):
        if was_code or any(map(is_code, lines)):
            # ----- the old lines come back once, with the first piece
            say = next(filter(is_code, lines), lines[0])
            found.append(Undo(f'{path}:{start + at + 1}  {short(say)}', path,
                              start + at, len(lines), old))
            old, was_code = [], False
    if was_code:
        say = next(filter(is_code, old))
        found.append(Undo(f'{path}:{start + 1}  gone: {short(say)}', path,
                          start, len(new), old))
    return found


def paragraphs(lines: list[str]) -> list[tuple[int, list[str]]]:
    """Groups of lines without a blank one, and where each begins."""
    found: list[tuple[int, list[str]]] = []
    blank = True
    for at, line in enumerate(lines):
        if not line.strip():
            blank = True
            continue
        if blank:
            found.append((at, []))
        found[-1][1].append(line)
        blank = False
    return found


def is_code(line: str) -> bool:
    """False for an empty line or a comment."""
    return bool(line.strip()) and not COMMENT.match(line.strip())


def short(line: str) -> str:
    """The start of a line, to recognise it by."""
    text = line.strip()
    return text if len(text) <= SHOWN else text[:SHOWN - 3] + '...'


def read_list(text: str) -> list[Swap]:
    """Read breakages somebody wrote down. See the README for the form."""
    found = []
    for block in re.split(r'^(?=# )', text, flags=re.M):
        lines = [line for line in block.splitlines() if line.strip()]
        if not lines or not lines[0].startswith('# '):
            continue
        title = lines[0][2:].strip()
        if len(lines) < 3 or lines[1][0] in '+-':
            raise ValueError(f'"{title}": after the title comes the file, '
                             'then lines with - and +')
        old = [line[1:].removeprefix(' ') for line in lines[2:]
               if line[0] == '-']
        new = [line[1:].removeprefix(' ') for line in lines[2:]
               if line[0] == '+']
        found.append(Swap(title, lines[1].strip(), '\n'.join(old),
                          '\n'.join(new)))
    return found
