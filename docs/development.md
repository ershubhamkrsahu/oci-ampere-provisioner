# Development

Use Python 3.11 or newer on Linux. Local tests have passed on Python 3.11, 3.12 and 3.14. The GitHub-hosted workflow has not run because the repository is unpublished.

```sh
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/pytest --cov=oci_provisioner --cov-report=term-missing
.venv/bin/python -m build
```

Tests use synthetic metadata, mock SDK clients and documentation-reserved addresses. Never add credentials or run launch operations as part of verification. Validate safety properties at observable boundaries: token persistence before submission, lock exclusion, terminal-state persistence and no repeated notifications.

Before every commit inspect `git status`, `git diff --check`, `git diff --cached --stat`, and `git diff --cached`; remove secrets and runtime artifacts. Preserve real timestamps and existing history. Development commits should be separated by at least six minutes under this repository's initial build requirements. Never backdate commits.

Runtime dependency updates: use `uv pip compile pyproject.toml --python-version 3.11 --generate-hashes -o requirements.lock`, review every version change, then verify installation and tests on both supported Python versions. Development tools remain version-flexible; runtime installation uses hashes. CI actions are pinned to commit SHAs and use read-only permissions.

The built-in secret scanner checks tracked files for high-confidence key/token/OCID patterns. It is not a complete credential detector: inspect staged diffs manually and enable GitHub secret scanning after publication.
