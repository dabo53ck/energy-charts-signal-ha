# Testing

The tests need no network and no Home Assistant instance. API answers come
from real answers in `tests/fixtures/` (see the README there).

## Local setup

The tests use Home Assistant's own test package, `pytest-homeassistant`,
which brings the matching Home Assistant version:

```bash
python3.14 -m venv .venv
.venv/bin/pip install -r requirements-test.txt
```

CI tests two Home Assistant versions: the declared minimum (`hacs.json`,
currently 2026.12) and the latest release. To test the minimum locally, use
a second virtual environment:

```bash
python3.14 -m venv venv-ha2026.12
venv-ha2026.12/bin/pip install \
  "pytest-homeassistant[bluetooth]>=2026.12.0,<2027.1.0" pytest-cov
```

## Running the checks

```bash
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy
.venv/bin/pytest --cov --cov-report=term-missing
venv-ha2026.12/bin/pytest --cov --cov-report=term-missing
```

Coverage must stay at or above the floor in `pyproject.toml` (`fail_under`).

## On a live instance

Copy `custom_components/energy_charts_signal` into `/config/custom_components/`
of a test instance, restart Home Assistant and add the integration. Enable
debug logging on the entry to see each fetch and the stored forecast.
