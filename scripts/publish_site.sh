#!/usr/bin/env bash
# Build the static site and publish it to the gh-pages branch.
#
# Publishing is deliberately manual: this project does not run GitHub Actions.
# Run from the repository root after committing dataset changes.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-$ROOT/.venv/bin/python}"
if [[ ! -x "$PYTHON" ]]; then
  PYTHON="python3"
fi

echo "Building site..."
"$PYTHON" scripts/build_site.py --out "$ROOT/site"

TMP="$(mktemp -d)"
trap 'git worktree remove "$TMP" --force >/dev/null 2>&1 || true' EXIT

if git show-ref --verify --quiet refs/heads/gh-pages; then
  git worktree add "$TMP" gh-pages >/dev/null
else
  git worktree add --detach "$TMP" HEAD >/dev/null
  git -C "$TMP" checkout --orphan gh-pages >/dev/null 2>&1
  git -C "$TMP" rm -rf --ignore-unmatch . >/dev/null
fi

find "$TMP" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +

cp -a "$ROOT/site/." "$TMP/"
git -C "$TMP" add -A

if git -C "$TMP" diff --cached --quiet; then
  echo "No site changes to publish."
  exit 0
fi

git -C "$TMP" commit -m "site: publish the static Open Broadway Dataset website"
git -C "$TMP" push origin gh-pages

echo "Published to https://peva3.github.io/open-broadway-dataset/"
echo "After GitHub Pages reports built, run: python3 scripts/ping_indexnow.py"
