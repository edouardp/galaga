# Local Release Validation — 2026-12-20

## Validated revision

Source revision: `b4ac86d05ac1e8558081b8486dd48f94cce4d991`, branch
`rex-control/galaga/verify-release-gate-2`. The tracked tree was unchanged;
untracked `.codex-nats.sock` and `.codex-nats/` were present throughout.
Consequently this is not the clean-checkout gate required for release approval.
The jointly released distributions carry `2.0.0b3`; experimental Mermaid
carries `0.2.0`. No publication was attempted.

**Result: failed.** The AnyWidget README's executable examples fail, and
`make validate` consequently stops at the release-workflow tests. The gate
must be rerun after correction from a clean, tracked checkout.

## Results

| Check | Result |
|---|---|
| `make validate` | Failed: one AnyWidget README example; stopped at `test-release` |
| `make pre-commit` | Passed all hooks |
| `make check` | Passed: six wheels and sdists, Galaga runtime inventory, and Twine |
| `uv lock --check --offline` | Passed |
| Full source, Python 3.11.15 | 11,267 passed, 179 skipped, 1 failed |
| Full source, Python 3.14.4 | 11,495 passed, 52 skipped, 1 failed |
| Marimo coverage, Python 3.14.4 | 104 passed |
| Dedicated Chromium rendering and CGA3D tests | 32 passed after matching browser installation |
| Full installed-wheel suite, Python 3.11.15 | 11,284 passed, 162 skipped, 1 failed |
| Full installed-wheel suite, Python 3.14.4 | 11,527 passed, 20 skipped, 1 failed |
| Installed-wheel CGA3D offline browser assets | 15 passed on Python 3.14 |
| Installed-wheel CSTA twistor notebook test | 7 passed on 3.14; 7 skipped on 3.11, which cannot run the notebook |
| Core wheel, declared dependencies only | Numeric smoke passed in clean 3.11 and 3.14 environments |
| Fresh wheel environments | `uv pip check` passed; audits found no known vulnerabilities in auditable distributions |
| Documentation relative file links | 1,188 targets in 327 tracked Markdown files passed; external URLs and heading anchors not checked |

The full suites include repository release tests and all companions. The
3.14 installed-wheel gallery ran with source-package path injection removed.
No tests were deselected and no coverage exclusions were added. Skips include
3.11-only notebook incompatibilities, dimensional and platform cases; source
runs also skipped browser tests before the matching browser was installed.

## Failure and reviewed diagnostics

`tests/release/test_companion_readmes.py::test_companion_readme_examples[galaga_anywidget]`
executes Python fences in order. In `packages/galaga_anywidget/README.md`,
line 89 assigns `plane` an `Oblique2DPlot`; line 300 passes that value to
`cga3d`, whose `set_objects` raises `TypeError: 'Oblique2DPlot' object is not
iterable`. This occurs in `make validate` and both source and installed-wheel
full suites. Runtime code was not changed.

The first browser run produced 32 setup errors because the locked Playwright
installation downloaded Chromium build 1255 while the independent test
environment's Playwright 1.66.1 required build 1260. Installing the latter
with its own `python -m playwright install --only-shell chromium` resolved
the setup issue; the rerun passed. The installed-wheel CGA3D browser test was
copied beside site-packages so its fixture served the wheel's static assets,
not the source tree.

Both fresh-environment audits explicitly report `galaga-mermaid==0.2.0` as
unavailable on PyPI and therefore unauditable; its dependencies were audited.
The type checker reported zero errors and 12 warnings: dynamic `__all__`,
redundant casts, and unnecessary numeric or boolean conversions. No warning
suppression was added. The initial sandboxed top-level commands failed because
the existing uv cache was not writable; the results above are their reruns
with the required access.

## Coverage and environments

Branch coverage on Python 3.11 was 96.43% line, 91.74% branch, and 95.19%
combined for Galaga; the October gate recorded 95.77%, 90.36%, and 94.33%.
The current numeric core has 1,439/1,459 statements and 584/598 branches
covered (98.35% combined), versus October's 96.60% combined. These figures
reflect changed source and test scopes, not a line-by-line coverage comparison.
The largest current combined gaps include facade catalog (88.76%), config
(89.33%), and composition (89.81%). Marimo on 3.14 remains 89.21% line,
79.59% branch, and 86.43% combined, matching October.

Both environments ran on macOS ARM64 with pytest 9.2.0, coverage 7.18.0,
Marimo 0.24.2, and Playwright 1.66.1. NumPy was 2.4.6 on Python 3.11 and
2.5.5 on Python 3.14. The five package classifiers remain Beta and their
Galaga floors are `>=2.0.0b3`; final-release metadata and post-publication
checks remain release-stage work. Migration-guide completeness and external
documentation links were not independently certified by this run.

## Reproduction and evidence

Repository gates: `make validate`, `make pre-commit`, `make check`, and
`uv lock --check --offline`. Source environments installed the applicable
local packages as editables plus pytest, pytest-cov, Matplotlib, Playwright,
and pip-audit. The source and separate Marimo coverage commands were:

```shell
COVERAGE_FILE=/tmp/galaga-gate-311.coverage /tmp/galaga-gate-py311/bin/python -m pytest packages tests -q -ra --cov=galaga --cov-branch --cov-report=term --cov-report=json:/tmp/galaga-gate-311-coverage.json
COVERAGE_FILE=/tmp/galaga-gate-314.coverage /tmp/galaga-gate-py314/bin/python -m pytest packages tests -q -ra --cov=galaga --cov-branch --cov-report=term --cov-report=json:/tmp/galaga-gate-314-coverage.json
COVERAGE_FILE=/tmp/galaga-gate-marimo.coverage /tmp/galaga-gate-py314/bin/python -m pytest packages/galaga_marimo/tests -q --cov=galaga_marimo --cov-branch --cov-report=json:/tmp/galaga-gate-marimo-coverage.json
```

The dedicated browser command set `GALAGA_REQUIRE_BROWSER_TESTS=1` and ran
`python -m pytest packages/galaga_annotation/tests/test_katex_browser.py
packages/galaga_anywidget/tests/test_cga3d_browser.py -q -ra`. Browser setup
used `uv run --group browser-test playwright install --only-shell chromium`,
then the matching independently installed Playwright's equivalent command.

Fresh wheel environments installed all applicable built wheels and test tools.
The full command was `PYTHONPATH=/tmp:. python -m pytest -p galaga_wheel_guard
--import-mode=importlib packages tests -q -ra`. The temporary plugin checked
runtime module origins under the environment prefix, rejected editable runtime
metadata, and removed source paths from gallery subprocesses. `/tmp/tools`
contained a separate copy of development-only rendering test helpers. The
twistor and installed-asset browser tests were also run separately under the
same origin guard. Dependency checks used `uv pip check --python <venv>/bin/python`
and `<venv>/bin/pip-audit --format json --output <report>`.

Logs and coverage JSON are retained under `/tmp/galaga-gate-*` and
`/tmp/galaga-wheel*`; the origin guard and link checker are
`/tmp/galaga_wheel_guard.py` and `/tmp/galaga_links.py`. These temporary paths
are local evidence, not release artifacts.
