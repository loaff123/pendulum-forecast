# Releasing the demo

[GitHub Pages](https://loaff123.github.io/pendulum-forecast/) publishes the root of the [gh-pages branch](https://github.com/loaff123/pendulum-forecast/tree/gh-pages). The branch contains only the static build. The [main workflow](../.github/workflows/pages.yml) checks the build and independently recomputes the scores. It has read-only access. A release is a separate fast-forward push by a maintainer.

## Verify and build

Use Bash from a clean checkout of [loaff123/pendulum-forecast](https://github.com/loaff123/pendulum-forecast) after following the [Python setup](../README.md#run-and-test). Stop if any check fails. Only publish a reviewed main commit. If the model or data have changed, run `python -m pendulum` first, review the regenerated files and commit the changes on main before continuing.

```bash
set -e
repo=loaff123/pendulum-forecast
url="https://github.com/$repo.git"
test "$(gh api user --jq .login)" = loaff123
test "$(gh api "repos/$repo" --jq 'select(.visibility=="public" and .permissions.push) | .full_name')" = "$repo"
test "$(git remote get-url origin)" = "$url"
test "$(git remote get-url --push --all origin)" = "$url"
test "$(gh api "repos/$repo/pages" --jq '.source.branch + .source.path')" = gh-pages/
git fetch origin
test "$(git branch --show-current)" = main
test -z "$(git status --porcelain)"
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)"
source .venv/bin/activate
python build.py
python -m pytest -q
```

## Publish only the static files

Use an unused worktree path. The equality check stops the release if an old or unrelated file is still present. Inspect differences before continuing. If nothing changed, the deployed branch already matches the build.

```bash
site=../pendulum-pages-release
git worktree add --detach "$site" origin/gh-pages
cp -R dist/. "$site/"
diff -qr --exclude=.git dist "$site"
git -C "$site" add --all
git -C "$site" diff --cached --check
git -C "$site" diff --cached --stat
git -C "$site" diff --cached
```

After reviewing the files, run the following only when the staged diff contains the intended changes. Never force-push.

```bash
git -C "$site" commit -m "Publish static demo from $(git rev-parse HEAD)"
git -C "$site" log --stat origin/gh-pages..HEAD
git -C "$site" ls-tree -r --name-only HEAD
git -C "$site" push --dry-run origin HEAD:refs/heads/gh-pages
git -C "$site" push origin HEAD:refs/heads/gh-pages
sha=$(git -C "$site" rev-parse HEAD)
test "$(gh api "repos/$repo/commits/gh-pages" --jq .sha)" = "$sha"
git worktree remove "$site"
```

## Verify the live release

Allow time for the [Pages run](https://github.com/loaff123/pendulum-forecast/actions) to appear. Then check the specific release commit and run the browser tests in fresh signed-out contexts.

```bash
run=$(gh run list -R "$repo" --commit "$sha" --limit 1 --json databaseId --jq '.[0].databaseId')
test -n "$run"
gh run watch "$run" -R "$repo" --exit-status
gh api "repos/$repo/pages" --jq '{html_url,status,public,source}'
DEMO_URL=https://loaff123.github.io/pendulum-forecast/ python -m pytest tests/test_browser.py -q
```

If a deployment fails, check [Settings → Pages](https://github.com/loaff123/pendulum-forecast/settings/pages) for **Deploy from a branch**, **gh-pages**, **/ (root)**. See [GitHub’s publishing-source guide](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site).
