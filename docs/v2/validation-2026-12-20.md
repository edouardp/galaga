# Local Release Validation — 2026-12-20

## Validated revision

Source revision: `4843a3d201cd6435be16f6ef891ce7b154238ce1`, the committed
current `main` including the AnyWidget README correction. Validation ran from a
fresh clean clone at `/tmp/galaga-clean-gate`; `git status --porcelain` was
empty before the gate and remained empty afterward for tracked files. The
jointly released distributions carry `2.0.0b3`; experimental Mermaid carries
`0.2.0`. No publication or push was attempted.

The previous candidate at `b4ac86d` failed the AnyWidget README executable
example because an `Oblique2DPlot` was passed to `cga3d`. That failure was
fixed by `4843a3d` (`Fix anywidget README example variables`), and the full
README example check now passes.

**Result: passed.** Every required repository gate, source suite,
installed-wheel suite, browser check, clean-environment smoke test, dependency
audit, and documentation check passed from the clean checkout. Remaining skips
and reviewed exceptions are recorded below.

## Results

| Check | Result |
|---|---|
| `make validate` | Passed: lint, bandit, `pip-audit`, pyrefly, rumdl, and all test targets |
| `make pre-commit` | Passed all 13 hooks |
| `make check` | Passed: six wheels and sdists, Galaga runtime inventory, and Twine for all twelve artifacts |
| `uv lock --check --offline` | Passed (105 packages resolved) |
| Full source suite, Python 3.11.15 | 11,285 passed, 162 skipped, 0 failed |
| Full source suite, Python 3.14.4 | 11,528 passed, 20 skipped, 0 failed |
| Marimo coverage suite, Python 3.14.4 | 104 passed |
| Dedicated Chromium rendering and CGA3D tests, Python 3.14.4 | 32 passed with `GALAGA_REQUIRE_BROWSER_TESTS=1` |
| Full installed-wheel suite, Python 3.11.15 | 11,285 passed, 162 skipped, 0 failed |
| Full installed-wheel suite, Python 3.14.4 | 11,528 passed, 20 skipped, 0 failed |
| Installed-wheel CGA3D offline browser assets | 15 passed on 3.11 and 15 passed on 3.14 |
| Installed-wheel CSTA twistor notebook test | 7 passed on 3.14; 7 skipped on 3.11, which cannot run t-string notebooks |
| Core wheel with declared dependencies only (`galaga` + `numpy`) | Numeric smoke passed in clean 3.11 and 3.14 environments |
| Fresh-environment dependency consistency | `uv pip check` passed for both full wheel environments and both core-only environments |
| Fresh-environment vulnerability audits | No known vulnerabilities in auditable distributions; `galaga-mermaid==0.2.0` explicitly skipped as unpublished on PyPI |
| Documentation relative file links | 328 tracked Markdown files and 1,190 relative file targets passed; external URLs and heading anchors were not checked |
| Release documentation/README example tests | 16 passed on 3.14; 15 passed and 1 Marimo-only skip on 3.11 |

The full suites include repository release tests and all companion packages,
including experimental Mermaid. No tests were deselected and no coverage
exclusions were added. The 3.14 installed-wheel gallery ran with source-package
path injection removed by the guard plugin.

## Coverage and environments

Branch coverage on Python 3.11 was 96.43% line (8,380/8,690), 91.74% branch
(2,877/3,136), and 95.19% combined for Galaga, matching the previous gate's
reviewed figures. The full 3.14 source run collected 96.44% line
(8,365/8,674), 91.77% branch (2,878/3,136), and 95.20% combined. Marimo on
Python 3.14 remains 89.21% line (215/241), 79.59% branch (78/98), and 86.43%
combined, matching October. Largest reviewed Galaga gaps remain facade catalog
(89%), config (89%), and composition (90%).

Both environments ran on macOS 27.3 ARM64 with Python 3.11.15 and 3.14.4,
uv 0.13.12, pytest 9.2.0, coverage 7.18.0, Marimo 0.24.2, and Playwright
1.66.1. NumPy was 2.4.6 on Python 3.11 and 2.5.5 on Python 3.14. Matching
Playwright Chromium build 1260 was already present in the fresh environments'
browser cache, so no additional browser download was needed. The five package
classifiers remain Beta and their Galaga floors are `>=2.0.0b3`;
final-release metadata and post-publication checks remain release-stage work.
Migration-guide completeness and external documentation links were not
independently certified by this run.

## Reviewed diagnostics and exceptions

- The AnyWidget README failure from `b4ac86d` is resolved by `4843a3d`;
  `tests/release/test_companion_readmes.py` executes all five companion README
  examples and passes on Python 3.14 (Marimo is skipped on 3.11 as designed).
- Installed-wheel validation used fresh venvs containing the built wheels only.
  The guard plugin checked every runtime package module resolved under the
  environment prefix and rejected editable `direct_url.json` metadata. It also
  removed inherited `PYTHONPATH` from gallery subprocess environments so the
  documented Marimo examples ran against installed wheels.
- Repository-only rendering helpers under `packages/galaga/tools` were copied
  to `/tmp/galaga-gate3-helpers/tools` for installed-wheel test collection; the
  guard still verified that no runtime package loaded from source. The
  installed-wheel CGA3D browser test was copied into the wheel environment's
  site-packages so its fixture served the wheel's static assets. The CSTA
  twistor test was likewise copied into the wheel environment so its fixture's
  source-package prepend paths were absent and its notebook imports resolved to
  installed wheels; the example source file itself came from the clean
  checkout.
- Skips in the source and wheel suites cover Python 3.11's inability to run
  t-string notebooks or `galaga-marimo`, dimensional Chisolm test cases, and
  the platform-specific `longdouble` precision case. No browser test skipped
  after the matching Chromium browser was available.
- Both fresh-environment audits report `galaga-mermaid==0.2.0` as unavailable
  on PyPI and therefore unauditable; all of its dependencies and every other
  auditable distribution had no known vulnerabilities. The type checker
  reported 0 errors and 12 warnings (dynamic `__all__`, redundant casts, and
  unnecessary numeric/boolean conversions). No warning suppression was added.

## Reproduction and evidence

Clean checkout setup:

```shell
git clone /Users/edouard/source/galaga /tmp/galaga-clean-gate
git -C /tmp/galaga-clean-gate checkout 4843a3d
git -C /tmp/galaga-clean-gate status --porcelain   # empty
```

Repository gates from `/tmp/galaga-clean-gate`:

```shell
make validate
make pre-commit
make check
uv lock --check --offline
```

Source environments were created with `uv venv --python 3.11` and
`--python 3.14`, then installed the applicable local packages as editables plus
`pytest`, `pytest-cov`, Matplotlib, Playwright, and `pip-audit`. Full source
and separate Marimo coverage commands were:

```shell
COVERAGE_FILE=/tmp/galaga-gate3-311.coverage /tmp/galaga-gate3-py311/bin/python -m pytest packages tests -q -ra --cov=galaga --cov-branch --cov-report=term --cov-report=json:/tmp/galaga-gate3-311-coverage.json
COVERAGE_FILE=/tmp/galaga-gate3-314.coverage /tmp/galaga-gate3-py314/bin/python -m pytest packages tests -q -ra --cov=galaga --cov-branch --cov-report=term --cov-report=json:/tmp/galaga-gate3-314-coverage.json
COVERAGE_FILE=/tmp/galaga-gate3-marimo.coverage /tmp/galaga-gate3-py314/bin/python -m pytest packages/galaga_marimo/tests -q --cov=galaga_marimo --cov-branch --cov-report=json:/tmp/galaga-gate3-marimo-coverage.json
```

Dedicated browser rendering and CGA3D tests:

```shell
GALAGA_REQUIRE_BROWSER_TESTS=1 /tmp/galaga-gate3-py314/bin/python -m pytest packages/galaga_annotation/tests/test_katex_browser.py packages/galaga_anywidget/tests/test_cga3d_browser.py -q -ra
```

Fresh wheel environments installed the six applicable artifacts built by
`make check` and test tools. The full installed-wheel command was:

```shell
PYTHONPATH=/tmp/galaga-gate3-helpers:. /tmp/galaga-gate3-wheel311/bin/python -m pytest -p galaga_wheel_guard --import-mode=importlib packages tests -q -ra
PYTHONPATH=/tmp/galaga-gate3-helpers:. /tmp/galaga-gate3-wheel314/bin/python -m pytest -p galaga_wheel_guard --import-mode=importlib packages tests -q -ra
```

The installed-wheel CGA3D and twistor checks ran the copied test files under
the same origin guard; Python 3.11 also ran the twistor file (all seven tests
skipped by its version marker). Core-only environments installed just the
Galaga wheel and its declared `numpy` dependency and executed geometric/outer
product numeric smoke checks. Dependency checks used
`uv pip check --python <venv>/bin/python` and
`<venv>/bin/pip-audit --format json --output <report>`. Relative Markdown
links were checked with `/tmp/galaga_links.py` over `git ls-files '*.md'`.

Logs, coverage JSON, audit JSON, and wheel environments are retained under
`/tmp/galaga-gate3-*`, `/tmp/galaga-clean-gate`, and
`/tmp/galaga-gate3-helpers`. These temporary paths are local evidence, not
release artifacts.
