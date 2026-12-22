"""The command line."""
import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .breakages import Swap, Undo, read_list, undoes
from .copies import copy_of
from .project import Project
from .tests_run import run

MISSED, WRONG = 1, 2
# ----- copies run side by side, but the computer stays usable
JOBS = max(1, min(4, (os.cpu_count() or 2) // 2))
# ----- a loop that never ends is a broken program too
SLOWEST, PATIENCE = 20.0, 5
TAIL = 2000


def options() -> argparse.ArgumentParser:
    """What can be said on the command line."""
    say = argparse.ArgumentParser(
        prog='crashout', usage='crashout [LIST] [options] -- TEST COMMAND',
        description='Breaks your code on purpose, in throwaway copies, and '
        'shows which breakages your tests do not notice. Without a list it '
        'undoes each piece of your last change, one at a time.')
    say.add_argument('list', nargs='?', type=Path,
                     help='a file with breakages of your own')
    say.add_argument('--since', metavar='COMMIT',
                     help='undo everything since this commit or branch')
    say.add_argument('--only', metavar='TEXT', default='',
                     help='only breakages with this text in them')
    say.add_argument('--with', dest='extra', action='append', default=[],
                     metavar='PATH', help='an ignored file or folder that '
                     'the tests need, such as .env')
    say.add_argument('--jobs', type=int, default=JOBS,
                     help=f'how many copies at once (here: {JOBS})')
    return say


def split(args: list[str]) -> tuple[list[str], list[str]]:
    """Everything after "--" is the command that runs the tests."""
    if '--' not in args:
        return args, []
    at = args.index('--')
    return args[:at], args[at + 1:]


def collect(said: argparse.Namespace, project: Project,
            ) -> tuple[list[Undo] | list[Swap], str]:
    """The breakages to try, and one line about them."""
    if said.list:
        found = read_list(said.list.read_text(encoding='utf-8'))
        about = f'from {said.list.name}'
    else:
        since, name = project.since(said.since)
        found = undoes(project.diff(since))
        about = f'since {name}, undone one at a time'
    return [item for item in found if said.only in item.title], about


def break_it(said: argparse.Namespace, command: list[str]) -> int:
    """Try every breakage. Returns how many the tests missed."""
    project = Project(Path.cwd())
    extra = project.dependencies() + [project.inside + name
                                      for name in said.extra]
    found, about = collect(said, project)
    if not found:
        print('There is nothing to break. Change some code first, or use '
              '--since or a list.')
        return 0
    with copy_of(project, extra) as folder:
        whole = run(command, folder / project.inside, None)
    if not whole.passed:
        raise ValueError('your tests fail before anything is broken:\n'
                         + whole.output[-TAIL:])
    print(f'{len(found)} to try, {about}. The tests take '
          f'{whole.seconds:.1f} s each time.\n', flush=True)
    limit = max(SLOWEST, PATIENCE * whole.seconds)

    def attempt(item: Undo | Swap) -> bool:
        """True when the tests notice."""
        with copy_of(project, extra) as folder:
            item.apply(folder)
            return not run(command, folder / project.inside, limit).passed

    missed = 0
    with ThreadPoolExecutor(max(1, said.jobs)) as pool:
        for item, noticed in zip(found, pool.map(attempt, found)):
            missed += not noticed
            print(f'  {"noticed" if noticed else "MISSED "}  {item.title}',
                  flush=True)
    print(f'\n{missed} of {len(found)} could be broken and no test would '
          'notice.' if missed else '\nYour tests notice every one of them.')
    return missed


def main() -> int:
    """Run the command. Returns the exit code."""
    sys.stdout.reconfigure(encoding='utf-8')
    args, command = split(sys.argv[1:])
    said = options().parse_args(args)
    if not command:
        print('crashout: how do you run your tests? For example:\n'
              '  crashout -- npm test', file=sys.stderr)
        return WRONG
    try:
        return MISSED if break_it(said, command) else 0
    except (ValueError, OSError) as error:
        print(f'crashout: {error}', file=sys.stderr)
        return WRONG
