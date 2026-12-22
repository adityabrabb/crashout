"""Breaks a tiny project whose tests are known to have one hole."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
BEFORE = 'def price(kites):\n    return kites * 5\n'
AFTER = '''def price(kites):
    if kites < 0:
        raise ValueError('less than nothing')
    # ten kites are cheaper
    total = kites * 5
    return total - 10 if kites >= 10 else total


def greet(name):
    return f'Hello {name}'
'''
TESTS = '''import unittest
from shop import price


class Shop(unittest.TestCase):
    def test_price(self):
        self.assertEqual(price(2), 10)
        self.assertEqual(price(10), 40)
'''


class Crashout(unittest.TestCase):
    """Runs the real command in a real repository."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.folder = Path(self.temp.name, 'my shop')
        self.folder.mkdir()
        self.git('init', '--quiet')
        self.write('shop.py', BEFORE)
        self.write('.gitignore', '__pycache__/\nvendor/\nkey.txt\n')
        self.commit()
        self.write('shop.py', AFTER)
        self.write('test_shop.py', TESTS)

    def tearDown(self):
        self.temp.cleanup()

    def write(self, name, text):
        path = self.folder / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding='utf-8', newline='')

    def git(self, *args):
        subprocess.run(['git', '-C', self.folder, '-c', 'user.name=x',
                        '-c', 'user.email=x@example.com', *args], check=True,
                       capture_output=True)

    def commit(self):
        self.git('add', '.')
        self.git('commit', '--quiet', '-m', 'x')

    def crashout(self, *args, tests=('-m', 'unittest')):
        """Run it. Returns the exit code and everything it printed."""
        env = {**os.environ, 'PYTHONPATH': str(HERE),
               'PYTHONIOENCODING': 'utf-8'}
        done = subprocess.run(
            [sys.executable, '-m', 'crashout', *args, '--', sys.executable,
             *tests], cwd=self.folder, env=env, capture_output=True,
            encoding='utf-8')
        return done.returncode, done.stdout + done.stderr

    def test_a_list_shows_the_hole(self):
        self.write('breakages.txt', '''Some words about this list.

# negative numbers are welcome
shop.py
- if kites < 0:
+ if False:

# the discount is gone
shop.py
-     return total - 10 if kites >= 10 else total
+     return total
''')
        code, said = self.crashout('breakages.txt')
        self.assertEqual(code, 1, said)
        self.assertIn('MISSED   negative numbers are welcome', said)
        self.assertIn('noticed  the discount is gone', said)
        self.assertIn('1 of 2 could be broken', said)

    def test_undoes_a_change_that_is_not_committed(self):
        code, said = self.crashout()
        self.assertEqual(code, 1, said)
        self.assertRegex(said, r'noticed  shop.py:2 ')
        self.assertRegex(said, r'MISSED   shop.py:9 .*def greet')
        self.assertNotIn('test_shop', said)

    def test_undoes_the_last_commit_or_a_branch(self):
        self.commit()
        self.assertIn('def greet', self.crashout()[1])
        self.write('more.py', 'KITES = 3\n')
        self.commit()
        self.assertNotIn('def greet', self.crashout()[1])
        self.assertIn('def greet', self.crashout('--since', 'HEAD~2')[1])
        only = self.crashout('--since', 'HEAD~2', '--only', 'more.py')[1]
        self.assertIn('1 of 1', only)

    def test_the_project_itself_never_changes(self):
        self.write('vendor/kept.txt', 'kept')
        self.write('key.txt', 'kept')
        self.write('test_needs.py', '''import unittest
from pathlib import Path


class Needs(unittest.TestCase):
    def test_needs(self):
        self.assertEqual(Path('vendor/kept.txt').read_text(), 'kept')
        self.assertEqual(Path('key.txt').read_text(), 'kept')
''')
        code, said = self.crashout('--with', 'key.txt')
        self.assertEqual(code, 1, said)
        self.assertEqual((self.folder / 'shop.py').read_bytes().decode(),
                         AFTER)
        self.assertTrue((self.folder / 'vendor/kept.txt').exists())
        left = Path(tempfile.gettempdir()).glob('crashout-*')
        self.assertEqual([x for x in left if (x / 'shop.py').exists()], [])

    def test_windows_line_endings(self):
        self.write('shop.py', AFTER.replace('\n', '\r\n'))
        self.write('list.txt', '# two lines\nshop.py\n-     total = kites * 5\n'
                   '-     return total - 10\n+     return 0\n')
        self.assertIn('noticed  two lines', self.crashout('list.txt')[1])

    def test_lines_that_were_taken_out_come_back(self):
        self.write('shop.py', AFTER.replace(
            "        raise ValueError('less than nothing')\n", '        pass\n'))
        self.commit()
        self.write('shop.py', AFTER.replace(
            '    if kites < 0:\n'
            "        raise ValueError('less than nothing')\n", ''))
        code, said = self.crashout()
        self.assertEqual(code, 1, said)
        self.assertRegex(said, r'MISSED   shop.py:2 +gone: if kites < 0:')

    def test_one_folder_of_a_repository_with_packages(self):
        self.temp.cleanup()
        self.folder = Path(self.temp.name, 'R&D', 'shop')
        self.folder.mkdir(parents=True)
        self.git('init', '--quiet', '..')
        self.write('shop.py', BEFORE)
        self.write('.gitignore', 'vendor/\nkey.txt\n__pycache__/\n')
        self.commit()
        self.write('shop.py', AFTER)
        self.write('test_shop.py', TESTS + (
            '        self.assertTrue(open("vendor/kite.txt").read())\n'
            '        self.assertTrue(open("key.txt").read())\n'))
        self.write('vendor/kite.txt', 'paper')
        self.write('key.txt', 'made up')
        code, said = self.crashout('--with', 'key.txt')
        self.assertEqual(code, 1, said)
        self.assertIn('noticed  shop/shop.py:2', said)
        self.assertIn('MISSED   shop/shop.py:9', said)
        self.assertEqual((self.folder / 'vendor/kite.txt').read_text(),
                         'paper')

    def test_says_what_is_wrong(self):
        self.write('list.txt', '# nowhere\nshop.py\n- not in there\n')
        code, said = self.crashout('list.txt')
        self.assertEqual(code, 2)
        self.assertIn('these lines are 0 times in shop.py', said)
        code, said = self.crashout('--since', 'nowhere')
        self.assertEqual(code, 2)
        self.assertIn('Needed a single revision', said)
        code, said = self.crashout(tests=('-c', 'raise SystemExit("oh no")'))
        self.assertEqual(code, 2)
        self.assertRegex(said, r'fail before anything is broken:\s+oh no')


if __name__ == '__main__':
    unittest.main()
