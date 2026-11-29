# Contributing to RPC Buddy

Thanks for your interest! RPC Buddy is a small project; bug reports, ideas and
pull requests are welcome.

## Reporting a bug or an idea

[Open an issue](https://github.com/YetAnotherGerrit/rpc-buddy/issues/new/choose)
and pick a template — they ask for everything that's needed:

- **Bug report** — something doesn't work as expected
- **Game not shown** — a Steam game doesn't show up on Discord
- **Music player not detected** — music from a player or website doesn't show up
- **Idea / new source** — improvements and new sources (launchers, players, …)

Debug output (`flatpak run io.github.YetAnotherGerrit.RpcBuddy --debug`) can
contain game names, song titles and file paths — please look through it and
remove anything you don't want to share. Security problems don't belong in
issues — see [SECURITY.md](SECURITY.md).

## Development setup

You need [uv](https://docs.astral.sh/uv/):

```bash
uv sync                               # Python 3.13 and all dependencies in .venv
uv run rpc-buddy                      # run with window and tray icon
uv run rpc-buddy --headless --debug   # run without GUI, verbose logging
uv run pytest                         # tests
uv run ruff check . && uv run ruff format --check .
```

Every push and pull request runs lint and tests on GitHub
(`.github/workflows/ci.yml`).

Building and installing the Flatpak is described in the
[README](README.md#build-it-yourself). To create a single-file bundle for
testers (see [DESIGN.md §8.3](DESIGN.md#83-test-builds-for-friends)):

```bash
flatpak-builder --repo=repo --force-clean build-dir flatpak/io.github.YetAnotherGerrit.RpcBuddy.yml
flatpak build-bundle repo rpc-buddy.flatpak io.github.YetAnotherGerrit.RpcBuddy \
    --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo
```

The design, decisions and test results are in [DESIGN.md](DESIGN.md); ideas
for later in [FUTURE_IDEAS.md](FUTURE_IDEAS.md).

### Updating a Python dependency

The Flatpak doesn't use `uv.lock`: its manifest
(`flatpak/io.github.YetAnotherGerrit.RpcBuddy.yml`) downloads its own wheel
files, pinned by URL and SHA-256. When you update a package, update both in
the same change:

1. `uv lock --upgrade-package <name>` and run the tests.
2. In the manifest, replace the wheel's `url` and `sha256` with the matching
   files from the package's PyPI page ("Download files"). `dbus-fast` has one
   wheel per architecture (x86_64 and aarch64), built for Python 3.13
   (`cp313`, the runtime's version); the others have one `py3-none-any` wheel.
3. Build the Flatpak and check that it still starts.

PySide6 is provided by `io.qt.PySide.BaseApp` and must stay on the same
version as the base app (`<6.12` in `pyproject.toml`). Dependabot only updates
the GitHub Actions; for Python packages it sends security alerts, not pull
requests.

### Maintenance

What updates itself or notifies the maintainer:

- **Security problems in Python packages:** Dependabot alert → update the
  package as above and release.
- **GitHub Actions:** Dependabot pull request, at most monthly → merge if CI
  is green.
- **Qt, Python and system libraries in the Flatpak:** come with the KDE
  runtime; users get fixes through `flatpak update`.
- **Discord's game list:** downloaded by the app at runtime.

Checked by hand:

1. **Python packages** — before each release or about every three months:
   `uv tree --outdated --depth 1`. Update as above; dev tools (ruff, pytest)
   only need `uv lock`.
2. **KDE runtime** — about once or twice a year. When a newer
   `org.kde.Platform` *and* a matching `io.qt.PySide.BaseApp` are available
   (`flatpak remote-ls --user flathub --runtime --columns=ref | grep
   org.kde.Platform/x86_64`), move up before the old one reaches end-of-life:
   `runtime-version` and `base-version` in the manifest, the PySide6 limit in
   `pyproject.toml` and, if the runtime's Python version changed,
   `.python-version`, `requires-python` and the `cp3xx` wheels.
3. **CI runner** — when GitHub warns that `ubuntu-24.04` is being retired:
   update `ci.yml` (and the apt package names if needed).

### Screenshots

Regenerate the screenshots in `docs/screenshots/` (made-up content only):

```bash
QT_QPA_PLATFORM=offscreen uv run python tools/make_screenshots.py
```

## Ground rules

- **Tests and lint must pass** — GitHub runs them on every push and pull request.
- **Only made-up content** in tests, docs and screenshots: no real game or song
  titles, no real Steam/Discord IDs, no real play times.
- **Privacy first:** RPC Buddy has no servers and no tracking. New network
  requests or sandbox permissions need a good reason — please discuss them in
  an issue first.
- **Text from outside is plain text:** titles and artists can come from
  websites; never render them as HTML (see DESIGN.md §13).
- **Keep the docs current:** update the README (and DESIGN.md where it
  describes behaviour) in the same pull request.
- New sources (launchers, players, …) are added as modules — see
  `src/rpc_buddy/module.py`.

By contributing, you agree that your contribution is licensed under
GPL-3.0-or-later, like the rest of the project.
