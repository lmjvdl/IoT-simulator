# Contributing to IoT Simulator

Thanks for helping improve this IoT device simulator / testing tool.

## Ways to contribute

- Report bugs and propose features via GitHub Issues
- Improve documentation under `docs/` and the README
- Add realistic examples under `examples/`
- Fix bugs or implement reviewed enhancements

## Development setup

Follow [docs/GettingStarted.md](docs/GettingStarted.md) and [docs/DeveloperGuide.md](docs/DeveloperGuide.md).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
python manage.py migrate
python manage.py test
python manage.py runserver
```

## Pull requests

1. Fork the repository (or create a branch if you have write access)
2. Create a focused branch (`fix/…`, `feat/…`, `docs/…`)
3. Keep changes small and related
4. Run tests (`python manage.py test` in `backend/`)
5. Update docs / CHANGELOG when behavior changes
6. Open a PR using the template and link related issues

## Code style

- Match existing Django / vanilla JS patterns
- Prefer clarity over cleverness
- Do not add heavy frontend frameworks without discussion
- Do not commit secrets, local databases, or build artifacts

## Commit messages

Use short, imperative subjects, optionally with a type prefix:

- `feat:` new user-facing capability
- `fix:` bug fix
- `docs:` documentation only
- `chore:` tooling, cleanup, packaging

## Code of conduct

Participation is governed by [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Security

Please report vulnerabilities privately as described in [SECURITY.md](SECURITY.md).
