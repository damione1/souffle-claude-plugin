# Soufflé plugins for Claude

This repository holds the Soufflé plugin, which teaches Claude to search the meetings that Soufflé saved on your Mac. To use it, read [the plugin's README](souffle/README.md).

## Tests

They need Python 3, Soufflé and Claude Code, and use invented data only:

```bash
export SOUFFLE_DB="$(python3 tests/fixture.py "$(mktemp -d)/normal")"
python3 -m unittest discover -s tests
```

If `claude` is not in your `PATH`, set `CLAUDE` to its full path. The design is in [docs/SPEC.md](docs/SPEC.md).
