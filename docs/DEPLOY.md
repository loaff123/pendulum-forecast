# Publish the static demo

These Bash commands target only [loaff123/pendulum-forecast](https://github.com/loaff123/pendulum-forecast). Run them at the source root after the [local checks](../README.md). Use a GitHub CLI login with permission to create a repository, push workflow files and manage Pages. Stop on any failed check.

## Check the destination

```bash
repo=loaff123/pendulum-forecast
url="https://github.com/$repo.git"
test "$(gh api user --jq .login)" = loaff123
gh api "repos/$repo" --jq '{full_name,visibility,permissions,has_pages}'
```

Only if the repository is absent, create it empty with `gh repo create "$repo" --public`. A 404 can also indicate missing access. Inspect any existing repository and reuse it only for this project. Leave unrelated or private repositories untouched.

```bash
expected=$(gh api "repos/$repo" --jq 'select(.visibility=="public" and .permissions.admin and .permissions.push) | .full_name')
test "$expected" = "$repo"
git ls-remote --heads "$url"
```

## Review the outgoing commit

Use the original checkout to preserve its SHA. To restore that checkout from the supplied Git bundle, run these commands from the directory containing the bundle, then follow the README setup in the new directory.

```bash
git clone -b main pendulum-forecast.bundle pendulum-forecast
cd pendulum-forecast
git remote set-url origin "$url"
```

If working from a fresh source ZIP alone, the following creates a new commit with a different SHA. Inspect the staged files for private data, credentials, caches and unrelated work before committing.

```bash
# Only for a clean source extraction without .git
git init -b main
git add .
git diff --cached --stat
git diff --cached
git commit -m 'Build Pendulum prediction'
git remote add origin "$url"
```

For any checkout, verify both remote URLs, review the entire outgoing history and confirm the push can fast-forward.

```bash
test "$(git remote get-url origin)" = "$url"
test "$(git remote get-url --push --all origin)" = "$url"
test -z "$(git status --porcelain)"
git fetch origin
git log --stat main --not --remotes=origin
git ls-tree -r --name-only main
git push --dry-run origin main:main
```

## Enable Pages and publish

If Pages is off, run `gh api --method POST "repos/$repo/pages" -f build_type=workflow`. Alternatively select **GitHub Actions** in [Settings → Pages](https://github.com/loaff123/pendulum-forecast/settings/pages) under **Build and deployment → Source**. Confirm the source before pushing. The [workflow](../.github/workflows/pages.yml) runs `python3 build.py` against the cached trajectories and uploads only `dist/`.

```bash
test "$(gh api "repos/$repo/pages" --jq .build_type)" = workflow
git push -u origin main:main
sha=$(git rev-parse main)
test "$(gh api "repos/$repo/commits/main" --jq .sha)" = "$sha"
```

If GitHub needs a branch before it can enable Pages, push the reviewed commit first, enable Pages, then run `gh workflow run pages.yml -R "$repo" --ref main`. Wait for the [Actions run](https://github.com/loaff123/pendulum-forecast/actions/workflows/pages.yml) for this SHA to appear before checking it.

```bash
run=$(gh run list -R "$repo" -w pages.yml --commit "$sha" --limit 1 --json databaseId --jq '.[0].databaseId')
gh run watch "$run" -R "$repo" --exit-status
gh api "repos/$repo/pages" --jq '{html_url,status,public}'
DEMO_URL=https://loaff123.github.io/pendulum-forecast/ .venv/bin/python -m pytest tests/test_browser.py -q
```

In a signed-out window at 1440×900 and 390×844, follow the README demo link to the [project subpath](https://loaff123.github.io/pendulum-forecast/). Check the console and asset requests, replay, pause, scrub across 20 s, change trials and drag laws, switch languages, reset, then follow the source link back. Record the SHA, URLs and observed results. Fix failures and repeat with the new SHA.

See GitHub’s [Pages source settings](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site), [Pages REST API](https://docs.github.com/en/rest/pages/pages#create-a-github-pages-site) and [workflow requirements](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages).
