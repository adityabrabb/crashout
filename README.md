# Crashout

**Breaks your code on purpose, and shows what your tests would never miss.**

![The line "if coupon > full:" is taken out. Tests without it: pass. MISSED.](docs/demo.gif)

To *crash out* is slang for losing it. Your code does it here on purpose, and
you see whether your tests even notice.

Your AI agent changed forty places and says all tests pass. But would they
fail if one of those changes were not there? Crashout takes the changes back
one at a time, each in its own throwaway copy, and runs your tests on every
copy. If they still pass, nothing guards that change.

This is from the evening it was written, on a real project:

```console
$ crashout --since 21c513d --only src/core/s -- node --import tsx --test tests/shelf.test.ts ...
36 to try, since 21c513d, undone one at a time. The tests take 0.8 s each time.

  ...
  noticed  src/core/shelf.ts:83  const before = await this.store.read(old?.path ?? path);
  noticed  src/core/shelf.ts:88  const sameFile = moved && same(old.path) === same(path);
  MISSED   src/core/shelf.ts:99  for (const { path } of this.notes.values()) {
  noticed  src/core/shelf.ts:102  if (ours && !P.isTouched(text)) await this.store.remo...
  ...

2 of 36 could be broken and no test would notice.
```

All 78 tests were green, and line 99 is what keeps a note from being deleted
while somebody is typing in it. It has a test now.

It works with any language and any test command. Your own files are never
touched, and nothing leaves your computer.

## Install

You need Python 3.10 or newer, and git.

```sh
pip install git+https://github.com/adityabrabb/crashout
```

## Use it

Everything after `--` is the command that runs your tests.

```sh
crashout -- npm test                       # what you have not committed yet
crashout --since main -- pytest -q         # a whole branch
crashout --only src/store -- go test ./... # only some of it
```

With nothing left to commit, it takes back the last commit. New files count
once git knows them (`git add`). Tests, documents, comments and lock files are
left alone.

### Break it your own way

Fixed a bug? Write down how to bring it back, and see whether the new test
really catches it:

```
# the cap on retries is gone
src/fetch.py
- for attempt in range(MAX_TRIES):
+ while True:

# an empty cart is allowed
src/cart.py
- if not items:
+ if False:
```

```sh
crashout breakages.txt -- pytest -q
```

After `#` comes a title, then the file, then the text to replace (`-`) and
what to put there (`+`). The old text has to be in the file exactly once. It is
a good form to ask an agent for: *write ten breakages for this change*.

### Good to know

- **Installed packages** (`node_modules`, `.venv`, `venv`, `vendor`, `Pods`)
  are linked into each copy, not copied. If your tests need another ignored
  file or folder, name it: `--with .env`.
- **A test that never ends** counts as noticed. It gets five times the normal
  time, and at least 20 seconds.
- **It ends with** 0 when your tests noticed everything, 1 when they missed
  something and 2 when it could not try.
- **Your tests run on broken code.** Do not use it with tests that reach a real
  server, a real database or files you care about.
- A piece is a group of changed lines without a blank line in between. Undoing
  one can also stop the program from starting, and then of course every test
  notices. So *noticed* is a hint, but *MISSED* is a fact.

For breakages it thinks up itself, look at mutation testers such as
[Stryker](https://stryker-mutator.io),
[mutmut](https://github.com/boxed/mutmut) or
[universalmutator](https://github.com/agroce/universalmutator). Crashout only
asks about the lines you just changed.

Made while testing [Neurodrill](https://github.com/adityabrabb/neurodrill).

MIT licence.
