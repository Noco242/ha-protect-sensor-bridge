# Contributing

Thanks for helping! Issues and pull requests in English or German are welcome.

## Reporting problems

Use the issue form and attach the **diagnostics file** (device page → ⋮ → Download
diagnostics). It shows what the console sends and hides passwords and addresses.
New sensor models are especially welcome: the diagnostics file is usually all that is
needed to support them.

## Development setup

You need Python 3.14.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements_test.txt
mypy                       # strict type check
pytest tests --cov=custom_components.protect_sensor_bridge
```

All checks also run on GitHub for every pull request (HACS, hassfest, mypy, tests with at
least 95 % coverage).

## Guidelines

- Every visible text goes into `strings.json` and both `translations/en.json` and
  `translations/de.json`.
- New behaviour needs a test. Use the fake sensor data in `tests/` – never real
  addresses, passwords or tokens.
- Add a line to `CHANGELOG.md` under the next version.
- Keep `quality_scale.yaml` up to date when a rule is affected.

## Releasing (maintainer)

1. Set the version in `manifest.json` and add the section to `CHANGELOG.md`.
2. Commit, then push a tag with the same version, e.g. `git tag v0.8.0 && git push --tags`.
3. GitHub creates the release with the notes from the changelog automatically.
