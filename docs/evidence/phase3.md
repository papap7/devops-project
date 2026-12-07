# Phase 3 evidence: CI

**Status:** in progress. 7 of 11 definition-of-done items done: changes reach `main` through a PR with a required passing check (sections 4 and 4b); test job first, build and push only on `main` (section 5); build on `ubuntu-24.04-arm` (section 6); push to GHCR with SHA and `latest` tags (section 7); package public (section 8); every action pinned to a full commit SHA, enforced by a repo setting (section 9); image scan fails the build on CRITICAL (section 10). Sections 2 and 3 show that ruleset `protect-main` did not apply to `main` at first, so the PR item was only met after the target fix. Section 1 shows the test workflow running, section 2 a failing test turning the check red, section 3 the ruleset finding.

**Date started:** 2026-12-02 | **Host:** Mac (Apple Silicon); GitHub-hosted runners `ubuntu-latest` (pytest, Python 3.15.2) and `ubuntu-24.04-arm` (image build and scan, sections 5 to 8 and 10); `devbox` (Trivy by hand, section 10a)

**Built from:** sections 1 to 4b: `.github/workflows/test.yml` at commit `c03d3e0`; ruleset `protect-main` (repo Settings, Rules; it is a GitHub setting, not a commit); sections 2 and 3: the broken test commit `249fae7` on branch `exp/failing-test` (PR #4, merged as `7116f03` after the revert `c60e797`; `tests/` and `app/` on `main` are unchanged by it). Sections 5 to 8: `Dockerfile` with `ARG`/`ENV COMMIT_SHA` (commit `84fd033`) and the workflow renamed to `.github/workflows/ci.yml` with the `build` job (commit `9be6246`), both merged in PR #8 as `7994995`. Section 9: `.github/workflows/ci.yml` on `main` at `f6c483d` (the file last changed in `9be6246`); repo setting "Require actions to be pinned to a full-length commit SHA" (Settings, Actions, General; a GitHub setting, not a commit); experiment commit `58a8c93` on branch `exp/unpinned-action` (PR #11, closed without merging). Section 10: scan step added in commit `124c5fe` (PR #14, merged as `723dc9e`); temporary test commit `34887ec` (PR #15, merged as `d8a0b55`); its revert `80164e0` (PR #16, merged as `7d00e89`). `ci.yml` is identical in `723dc9e` and `7d00e89`

---

## 1. The test workflow runs on a PR and again on `main`

**Claim:** the `test` workflow runs pytest on a pull request and again after the merge into `main`, and both runs pass.

**Command:**
```
gh run list
```

**Output:**
```
STATUS  TITLE                                          WORKFLOW  BRANCH       EVENT         ID           ELAPSED  AGE
✓       Merge pull request #1 from papap7/ci/test-job  test      main         push          46736226098  19s      about 1 minute ago
✓       ci: add test workflow                          test      ci/test-job  pull_request  46735686337  19s      about 4 minutes ago
```

**What it proves:** the workflow starts on both triggers (`pull_request` and `push` to `main`). Each run takes 19 seconds on an empty runner that installs Python and the pinned requirements from scratch.

## 2. A failing test turns the `pytest` check red

**Claim:** a PR with one broken test gets a failing `pytest` check.

**Setup:** I changed the expected string on line 12 of `tests/test_app.py` from `'<p>Hello World!</p>'` to `'<p>Hello</p>'` (commit `249fae7`, branch `exp/failing-test`, PR #4).

**Command:**
```
gh run view --log-failed
```

**Output** (excerpt; I removed the repeated `pytest  Test with pytest  <timestamp>` prefix from every line):
```
tests/test_app.py::test_default_route FAILED                             [ 25%]
tests/test_app.py::test_health_status PASSED                             [ 50%]
tests/test_app.py::test_get_version PASSED                               [ 75%]
tests/test_app.py::test_default_get_version PASSED                       [100%]
...
E       AssertionError: assert '<p>Hello World!</p>' == '<p>Hello</p>'
E
E         - <p>Hello</p>
E         + <p>Hello World!</p>
E         ?         +++++++

tests/test_app.py:12: AssertionError
FAILED tests/test_app.py::test_default_route - AssertionError: assert '<p>Hello World!</p>' == '<p>Hello</p>'
========================= 1 failed, 3 passed in 0.18s ==========================
##[error]Process completed with exit code 1.
```

**Screenshot:** the merge box of PR #4 before I fixed the ruleset. It shows "All checks have failed, 1 failing check", the line `test / pytest (pull_request) Failing after 10s` with no "Required" label, "No conflicts with base branch", and the "Merge pull request" button.

![PR #4 merge box before the ruleset fix: pytest failed, no Required label, no blocked message](img/phase3-before-fix-check-red.png)

**What it proves:** pytest exits with code 1 when a test fails, which fails the step, the job and the `pytest` check. The screenshot does not show a message saying that merging is blocked, and the check has no "Required" label (see section 3).

## 3. Finding: ruleset `protect-main` does not apply to `main`

**Claim:** I believed the ruleset blocked the merge of PR #4. The commands below show it does not apply to `main`.

**Commands** (run from my Claude Code session on my Mac, on 2026-12-02):
```
gh api repos/papap7/devops-project/rules/branches/main
gh api repos/papap7/devops-project/rulesets/<id>
gh api repos/papap7/devops-project/pulls/4
```

**Output:**
```
rules/branches/main:  (empty list, no rule applies to main)

rulesets/<id>, selected fields:
{"bypass_actors":[],"conditions":{"ref_name":{"exclude":[],"include":["refs/heads/\"main\""]}},"current_user_can_bypass":"never","enforcement":"active","name":"protect-main"}

pulls/4, selected fields:
{"mergeable":true,"mergeable_state":"unstable","merged":false,"state":"open"}
```

**What it proves:** the ruleset is active, but its include pattern is `refs/heads/"main"` with the quote characters inside it. That matches a branch literally named `"main"`, not `main`. The API therefore lists no rules for `main`, and GitHub reports PR #4 as `mergeable: true` with `mergeable_state: unstable`, not as blocked. I did not click "Merge pull request", so I have not tested what it would do. Not clicking was intentional: a merge would put a failing test on `main`.

## 4. After the fix: the rules apply to `main` and the failing PR is blocked

I corrected the ruleset target in Settings. The target is now `~DEFAULT_BRANCH` (GitHub's name for the default branch) instead of the pattern with the quotes.

**Claim:** `protect-main` now applies to `main`, and PR #4, which still has the failing test, cannot be merged.

**Commands:**
```
gh api repos/papap7/devops-project/rules/branches/main
gh api repos/papap7/devops-project/pulls/4
```
The second command was run from my Claude Code session on my Mac.

**Output:**
```
rules/branches/main:
[{"type":"deletion","ruleset_source_type":"Repository","ruleset_source":"papap7/devops-project","ruleset_id":28516098},{"type":"non_fast_forward","ruleset_source_type":"Repository","ruleset_source":"papap7/devops-project","ruleset_id":28516098},{"type":"pull_request","parameters":{"required_approving_review_count":0,"dismiss_stale_reviews_on_push":false,"required_reviewers":[],"require_code_owner_review":false,"require_last_push_approval":false,"required_review_thread_resolution":false,"require_extra_approval_for_unattributed_changes":true,"allowed_merge_methods":["merge","squash","rebase"]},"ruleset_source_type":"Repository","ruleset_source":"papap7/devops-project","ruleset_id":28516098},{"type":"required_status_checks","parameters":{"strict_required_status_checks_policy":true,"do_not_enforce_on_create":false,"required_status_checks":[{"context":"pytest","integration_id":15368}]},"ruleset_source_type":"Repository","ruleset_source":"papap7/devops-project","ruleset_id":28516098}]

pulls/4, selected fields:
{"mergeable":true,"mergeable_state":"blocked","state":"open"}
```

**Screenshot:** the merge box of PR #4 after the fix. The `test / pytest (pull_request)` check has a "Required" label, the "Merge pull request" button is greyed out, and the tooltip says "Merging is blocked due to failing merge requirements".

![PR #4 merge box after the ruleset fix: Required label, greyed merge button, Merging is blocked tooltip](img/phase3-after-fix-merge-blocked.png)

**What it proves:** the first command lists four rules for `main` (`deletion`, `non_fast_forward`, `pull_request` with 0 approvals, and `required_status_checks` on context `pytest` with the up-to-date policy), where it listed none before. `mergeable_state` changed from `unstable` to `blocked`, and the screenshot shows GitHub itself blocking the merge because of the failing required check. The ruleset now does what I thought it did in section 2.

## 4b. Reverting the broken test unblocks the merge

**Claim:** after the broken commit is reverted, the same PR gets a green `pytest` check and the merge button becomes available, so the ruleset blocks only the bad change.

**Commands:**
```
git revert --no-edit HEAD
git push
gh run view 46767363373
```
(`gh run watch` needs an interactive terminal, and I ran this from the Claude Code prompt, so I used `gh run view` with the run ID on the finished run.)

**Output:**
```
✓ exp/failing-test test papap7/devops-project#4 · 46767363373
Triggered via pull_request about 4 minutes ago

JOBS
✓ pytest in 9s (ID 143071538616)

For more information about the job, try: gh run view --job=143071538616
View this run on GitHub: https://github.com/papap7/devops-project/actions/runs/46767363373
```

**Screenshot:** none of the green PR before the merge, because I clicked "Merge pull request" before taking one. What I have instead: run `46767363373` succeeded with `headSha` `c60e7972e7f0463486013fef2f5e557c3a101a84`, which is the revert commit; `gh api repos/papap7/devops-project/pulls/4` returned `mergeable_state: clean` before the merge (read from my Claude Code session); and PR #4 merged at 2026-12-01T23:12:36Z as `7116f03`, after which the push run `46767537233` on `main` also succeeded. The net change on `main` is zero: `git diff 4be7a18 origin/main -- tests app` is empty.

**What it proves:** the same PR that was blocked with the broken test (section 4) got a green `pytest` check once the test was reverted, and GitHub then let me merge it. So the ruleset blocks only a failing change and allows a passing one: a failing test cannot reach `main` through a PR, and a green one can.

## 5. Test job first; build and push only on `main`

**Claim:** in `ci.yml`, the `build` job waits for `pytest` (`needs: pytest`) and runs only on a push to `main` (`if: github.ref == 'refs/heads/main' && github.event_name == 'push'`). On a PR it is skipped, so PR code never reaches GHCR.

**Commands** (on my Mac, 2026-12-03):
```
gh run view 46952424796 --json event,headBranch,headSha,jobs --jq '{event, headBranch, headSha: .headSha[:7], jobs: [.jobs[] | [.name,.conclusion]]}'
gh run view 46952730482
git log origin/main -1 --format=%H    # run right after the PR #8 merge, before later merges moved main
```

**Output:**
```
{"event":"pull_request","headBranch":"feat/build-push","headSha":"9be6246","jobs":[["pytest","success"],["build","skipped"]]}

✓ main ci · 46952730482
Triggered via push about 12 minutes ago

JOBS
✓ pytest in 14s (ID 143718318162)
✓ build in 28s (ID 143718542479)

ARTIFACTS
papap7~devops-project~N628H4.dockerbuild

799499596a87d549e2565766b6d83513bd328327
```

**What it proves:** the same workflow behaved differently on the two events. On PR #8 (`pull_request`), `pytest` passed and `build` was skipped. After the merge (`push` to `main`, merge commit `7994995`), `pytest` passed first and then `build` ran and succeeded. The `.dockerbuild` artifact is the build record that `docker/build-push-action` attaches to the run, not the image. A later finding: every merge to `main` builds and pushes, including docs-only merges (PRs #9 and #7 also produced images, see section 7).

## 6. Built on `ubuntu-24.04-arm`, image is `linux/arm64`

**Claim:** the `build` job ran on GitHub's arm64 runner, and the image in GHCR is `linux/arm64`, so it matches devbox without emulation.

**Command** (on my Mac):
```
gh run view --job=143718542479 --log | grep -m3 -iE "Image:|arm64"
```

**Output:**
```
build	Set up job	2026-12-02T19:31:10.2578559Z Image: ubuntu-24.04-arm
build	Set up job	2026-12-02T19:31:10.2580459Z Included Software: https://github.com/actions/runner-images/blob/ubuntu24-arm64/20261122.193/images/ubuntu/Ubuntu2404-Arm64-Readme.md
build	Set up job	2026-12-02T19:31:10.2582487Z Image Release: https://github.com/actions/runner-images/releases/tag/ubuntu24-arm64%2F20261122.193
```

**Commands** (on my Mac, from my Claude Code session, 2026-12-03): read the image's config straight from GHCR with an anonymous pull token, without downloading the image.
```
T=$(curl -s "https://ghcr.io/token?scope=repository:papap7/devops-project:pull" | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
# for each tag: get the manifest, take its config digest, read the config blob
curl -s -H "Authorization: Bearer $T" -H "Accept: application/vnd.docker.distribution.manifest.v2+json" https://ghcr.io/v2/papap7/devops-project/manifests/<tag>
curl -sL -H "Authorization: Bearer $T" https://ghcr.io/v2/papap7/devops-project/blobs/<config digest>
```

**Output** (selected fields of the config):
```
== 799499596a87d549e2565766b6d83513bd328327  config sha256:95c41d65d00430e7be789d50cb6162fdf406f3eb032ddf2d0ca202a6e8caab31
os/arch: linux/arm64
created: 2026-12-02T19:31:20.445272974Z
['COMMIT_SHA=799499596a87d549e2565766b6d83513bd328327']
User: appuser

== latest  config sha256:d4cd872648d75fb129da0bf927c0fd5a7206cd4d8f09a6ea33535ddd138e2377
os/arch: linux/arm64
created: 2026-12-02T19:44:28.992648212Z
['COMMIT_SHA=9663ee75b972dbcd938a9f96b92c5218eb5d8ed6']
User: appuser
```

**What it proves:** the job log names the runner `ubuntu-24.04-arm`, and the image config says `linux/arm64`, so the image was built natively for the same architecture as devbox (compare incident #9, the wrong-architecture experiment). The config also shows that the commit SHA is baked into each image as `COMMIT_SHA`, matching its tag, and that the container still runs as `appuser`.

## 7. Pushed to GHCR with the commit SHA and `latest` tags

**Claim:** each build on `main` pushes two tags: the full commit SHA, which never moves, and `latest`, which moves to the newest build.

**Commands** (on my Mac, from my Claude Code session, 2026-12-03; `$T` is the anonymous token from section 6):
```
curl -s -H "Authorization: Bearer $T" https://ghcr.io/v2/papap7/devops-project/tags/list
curl -sI -H "Authorization: Bearer $T" -H "Accept: application/vnd.docker.distribution.manifest.v2+json" https://ghcr.io/v2/papap7/devops-project/manifests/<tag> | grep -i docker-content-digest
gh run list --branch main --event push --limit 3 --json databaseId,headSha,conclusion --jq '.[] | [.databaseId, .headSha[:7], .conclusion] | @tsv'
```

**Output:**
```
{"name":"papap7/devops-project","tags":["799499596a87d549e2565766b6d83513bd328327","latest","c4d7d4e72498063c5eae6f84432bbbddbc8222d6","9663ee75b972dbcd938a9f96b92c5218eb5d8ed6"]}

latest                                    sha256:f4cac409b1d36e75224813a00908312cbdee7b86a5a75f2e281cd2da8bf08827
9663ee75b972dbcd938a9f96b92c5218eb5d8ed6  sha256:f4cac409b1d36e75224813a00908312cbdee7b86a5a75f2e281cd2da8bf08827
799499596a87d549e2565766b6d83513bd328327  sha256:eefb3e39df56ca8781eb10d5a1bd8332c8c54530b0cbcb51edaa635f7cfb702a

46955273380	9663ee7	success
46954671346	c4d7d4e	success
46952730482	7994995	success
```

**Screenshot:** the package page. It shows `Public`, the `latest` tag together with `9663ee75b972dbcd938a9f96b92c5218eb5d8ed6` on the newest version, and separate versions tagged `c4d7d4e72498063c5eae6f84432bbbddbc8222d6` and `799499596a87d549e2565766b6d83513bd328327`.

![GHCR package page: Public, latest and 9663ee7 on the newest version, older versions tagged c4d7d4e and 7994995](img/phase3-ghcr-package-tags.png)

**What it proves:** three merges to `main` (PR #8 as `7994995`, PR #9 as `c4d7d4e`, PR #7 as `9663ee7`) each produced an image tagged with its full commit SHA. `latest` has the same digest as `9663ee7`, the newest build, and no longer points at `7994995`, which keeps its own tag and digest. So `latest` moves and the SHA tags do not. That is why Phase 4 must compare and roll back by SHA tag or digest, not by `latest`.

## 8. The package is public

**Claim:** anyone can pull the image without logging in, so devbox can pull it without a token.

**Command** (on my Mac, from my Claude Code session, 2026-12-03; not logged in to ghcr.io in this command):
```
curl -s "https://ghcr.io/token?scope=repository:papap7/devops-project:pull"
```

**Output:** a JSON object with a `token` field (not copied here). With that anonymous token, the tag list, manifests and config in sections 6 and 7 were all readable. The package page in section 7 shows the `Public` label.

**What it proves:** the tag list, manifests and config in sections 6 and 7 were read with a token requested without any credentials. Those reads only succeed for a public package; for a private one GHCR refuses them without a login. A real `docker pull` from devbox is still to be done (it is the first step of Phase 4 anyway).

**Finding:** I did not change the package visibility, and my security log (github.com/settings/security-log, search `package`) shows no visibility change. GitHub's docs say a new package starts private, but this one was public from its first push out of a public repo.

## 9. Every action is pinned to a full commit SHA, and GitHub enforces it

**Claim:** every `uses:` line in my workflows points at a full 40-character commit SHA; each SHA is the commit its `# vX` comment names; and since I turned on the repo setting "Require actions to be pinned to a full-length commit SHA", GitHub refuses to run an unpinned action.

**Why it matters:** a tag like `v7` is a label that can be moved to different code (trivy-action, March 2026). A commit SHA always means the same code.

### 9a. All pins are full SHAs

**Commands** (on my Mac, on `main` at `f6c483d`, 2026-12-03):
```
grep -n "uses:" .github/workflows/*.yml
grep -n "uses:" .github/workflows/*.yml | grep -vE "@[0-9a-f]{40}( |$)"
```

**Output:**
```
17:      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
20:        uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
38:      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
41:        uses: docker/login-action@8aa5831fb8d48d8f76594c7ddde61ae58019f550  # v4.8.0
48:        uses: docker/build-push-action@c3c9e263c25d99ce0380d002d59b67737d91b0dc # v7.4.0

(second command: no output)
```

**What it proves:** `ci.yml` is the only workflow file, it uses four actions in five places, and the second command, which prints every `uses:` line not followed by `@` and exactly 40 hex characters, prints nothing. So no action is referenced by a tag or a short SHA.

### 9b. Each SHA is the release its comment names

**Commands** (on my Mac, 2026-12-03):
```
gh api repos/actions/checkout/git/ref/tags/v7.0.1 --jq '.object.type + " " + .object.sha'
gh api repos/actions/setup-python/git/ref/tags/v7.1.0 --jq '.object.type + " " + .object.sha'
gh api repos/docker/login-action/git/ref/tags/v4.8.0 --jq '.object.type + " " + .object.sha'
gh api repos/docker/build-push-action/git/ref/tags/v7.4.0 --jq '.object.type + " " + .object.sha'
```

**Output:**
```
commit 3d3c42e5aac5ba805825da76410c181273ba90b1
commit 6d4fd22b20465ccc0f7354476588e8df7c9ca0e0
commit 8aa5831fb8d48d8f76594c7ddde61ae58019f550
commit c3c9e263c25d99ce0380d002d59b67737d91b0dc
```

**What it proves:** each release tag points directly at a commit (type `commit`, a lightweight tag, so no second lookup is needed), and each of those commits is exactly the SHA in the matching `uses:` line in 9a. The version comments are accurate on 2026-12-03. If a tag is moved later, my pins still point at the reviewed code.

### 9c. The repo setting is on

**Command:**
```
gh api repos/papap7/devops-project/actions/permissions
```

**Output** before (run from my Claude Code session on my Mac while checking the branches, 2026-12-03) and after I turned the setting on (later the same day):
```
before: {"enabled":true,"allowed_actions":"all","sha_pinning_required":false}
after:  {"enabled":true,"allowed_actions":"all","sha_pinning_required":true}
```

**What it proves:** `sha_pinning_required` changed from `false` to `true`. `allowed_actions` is still `all`: any publisher is allowed, but only when pinned.

### 9d. Experiment: an unpinned action is refused

**Setup:** on branch `exp/unpinned-action` I changed line 20 of `ci.yml` from `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0` to `actions/setup-python@v7` (commit `58a8c93`) and opened PR #11.

**Commands** (on my Mac):
```
gh pr checks 11
gh run view 46962502869
gh run view 46962502869 --log-failed
```

**Output** (`--log-failed` excerpt: its last lines):
```
pytest	fail	6s	https://github.com/papap7/devops-project/actions/runs/46962502869/job/143754183298
build	skipping	0	https://github.com/papap7/devops-project/actions/runs/46962502869/job/143754288636

X exp/unpinned-action ci papap7/devops-project#11 · 46962502869
Triggered via pull_request about 3 minutes ago

JOBS
X pytest in 6s (ID 143754183298)
  X Set up job
- build in 0s (ID 143754288636)

ANNOTATIONS
X The action actions/setup-python@v7 is not allowed in papap7/devops-project because all actions must be pinned to a full-length commit SHA.
pytest: .github#31

pytest	Set up job	2026-12-02T20:22:08.9506665Z Prepare workflow directory
pytest	Set up job	2026-12-02T20:22:08.9810769Z Prepare all required actions
pytest	Set up job	2026-12-02T20:22:08.9877941Z Getting action download info
pytest	Set up job	2026-12-02T20:22:09.6655291Z ##[error]The action actions/setup-python@v7 is not allowed in papap7/devops-project because all actions must be pinned to a full-length commit SHA.
```

**Screenshot:** the `pytest` job page: "failed in 6s", the "Set up job" step marked failed, and line 27 of its log with the same error.

![pytest job on PR #11: Set up job failed with "actions/setup-python@v7 is not allowed ... must be pinned to a full-length commit SHA"](img/phase3-unpinned-action-blocked.png)

**What it proves:** with the setting on, GitHub stopped the job in "Set up job", while it was fetching the actions ("Getting action download info"), before any step ran. Checkout never ran and the unpinned action was never downloaded or executed. `build` was skipped because its `needs: pytest` failed, and the failed required check left PR #11 `BLOCKED`. I closed PR #11 without merging. So an unpinned action cannot run in this repo, even if I forget to pin one.

## 10. The image scan fails the build on CRITICAL

**Claim:** the `build` job builds the image without pushing it, scans it with Trivy, and pushes only if the scan finds no fixable CRITICAL vulnerability. A failed scan skips the push, so nothing new reaches GHCR. The pushed image is the exact image that was scanned.

**Why it matters:** `pytest` checks that my code works. It says nothing about the Debian and Python packages inside the image. In Phase 4, devbox will run whatever reaches GHCR.

### 10a. Baseline by hand on devbox

**Commands** (in devbox, 2026-12-07 session; Trivy's log timestamps are UTC, starting 2026-12-06T21:37Z). Every run used `docker run --rm aquasec/trivy:0.76.0 image --severity CRITICAL --timeout 15m` plus the flags and image below. I read the exit code with `echo $?` right after the scan (as a separate command, or after `;` or `&&` on the same line).

**Output** (summary of each run):
```
image                    extra flags                       result                     exit
nginx:1.21 (debian 11.3) --exit-code 1                     Total: 31 (CRITICAL: 31)   not read
nginx:1.21               --ignore-unfixed --exit-code 1    Total: 22 (CRITICAL: 22)   1
nginx:1.21               --ignore-unfixed                  Total: 22 (CRITICAL: 22)   0
nginx:stable (deb 13.8)  --ignore-unfixed --exit-code 1    0                          0
my image :latest         --ignore-unfixed --exit-code 1    0 (debian + 10 python-pkg) 0
my image :latest         --exit-code 1                     0 (debian + 10 python-pkg) not read reliably
```

**What it proves:** the 9 findings that `--ignore-unfixed` removed are the ones with status `affected`, `will_not_fix` or `fix_deferred` (no fixed version); all 22 left have status `fixed`. Trivy's exit code is 0 by default even with findings, so the gate only works with `--exit-code 1`. My own image had no CRITICAL findings before I added the scan to CI. The first attempt without `--timeout` stopped with `context deadline exceeded` (Trivy's default time limit), which is why the CI step sets a timeout.

### 10b. The scan step and its pins

**Command** (on my Mac):
```
git show 7d00e89:.github/workflows/ci.yml | sed -n '46,70p'
```

**Output:**
```
      -
        name: Build
        uses: docker/build-push-action@c3c9e263c25d99ce0380d002d59b67737d91b0dc # v7.4.0
        with:
          load: true
          push: false
          build-args: COMMIT_SHA=${{ github.sha }}
          tags: |
            ghcr.io/papap7/devops-project:${{ github.sha }}
            ghcr.io/papap7/devops-project:latest
          context: .
      -
        name: Run Trivy vulnerability scanner
        uses: aquasecurity/trivy-action@ed142fd0673e97e23eac54620cfb913e5ce36c25 # v0.36.0
        with:
          version: v0.76.0
          image-ref: ghcr.io/papap7/devops-project:${{ github.sha }}
          format: table
          exit-code: 1
          ignore-unfixed: true
          severity: CRITICAL
          timeout: 15m
      -
        name: Push
        run: docker push --all-tags ghcr.io/papap7/devops-project
```

**Commands** (on my Mac, from my Claude Code session, 2026-12-07): check that the pin is the commit behind `v0.36.0`, read the action's default Trivy version at that commit, and read the advisories.
```
gh api repos/aquasecurity/trivy-action/git/ref/tags/v0.36.0 --jq '.object.type + " " + .object.sha'
gh api repos/aquasecurity/trivy-action/git/tags/a9c7b0f06e461e9d4b4d1711f154ee024b8d7ab8 --jq '.tag + " -> " + .object.type + " " + .object.sha'
gh api "repos/aquasecurity/trivy-action/contents/action.yaml?ref=ed142fd0673e97e23eac54620cfb913e5ce36c25" -H "Accept: application/vnd.github.raw" | grep -A3 '^  version:'
gh api repos/aquasecurity/trivy/security-advisories
```

**Output** (advisories: ID, date, shortened summary and affected range of the four relevant ones):
```
tag a9c7b0f06e461e9d4b4d1711f154ee024b8d7ab8
v0.36.0 -> commit ed142fd0673e97e23eac54620cfb913e5ce36c25

  version:
    description: 'Trivy version to use'
    required: false
    default: 'v0.70.0'

GHSA-69fq-xp46-6x23  2026-03-21  Trivy ecosystem supply chain temporarily compromised   trivy =0.69.4; trivy-action <0.35.0; setup-trivy <0.2.6
GHSA-q3fv-x8vg-qqm4  2026-06-04  Helm chart tar bomb causes OOM                          trivy <0.71.0
GHSA-mcj4-mphf-j9ff  2026-06-15  Path traversal via a crafted vulnerability database     trivy <0.71.1
GHSA-8rc5-4fr6-64pw  2026-06-30  Path traversal in Trivy plugin manager                  trivy <0.72.0
```

**What it proves:** unlike the four actions in 9b, `v0.36.0` is an annotated tag: the ref points at a tag object (`a9c7b0f…`), and that object points at commit `ed142fd…`, which is the SHA in `uses:`. v0.36.0 is outside the March 2026 compromise range (trivy-action below 0.35.0). Pinning the action does not pin the Trivy binary it downloads: the default at this commit is `v0.70.0`, which is inside three advisory ranges, so the step sets `version: v0.76.0`, the version I tested on devbox. The vulnerability database is deliberately not pinned; it is downloaded fresh on every run.

### 10c. Three runs on `main`: pass, block, pass again

**Commands** (on my Mac, from my Claude Code session, 2026-12-07):
```
gh run list --workflow ci.yml --branch main --event push --limit 3 --json databaseId,headSha,conclusion,createdAt --jq '.[] | [.databaseId, .headSha[:7], .conclusion, .createdAt] | @tsv'
gh run view <run> --json jobs --jq '.jobs[] | select(.name=="build") | .steps[] | .name + ": " + .conclusion'
gh run view <run> --job <build job> --log | grep -E 'found version|Cache hit|Detected OS|Total:|##\[error\]|: digest:'
```

**Output:**
```
47724285538  7d00e89  success  2026-12-07T00:43:24Z
47723657756  d8a0b55  failure  2026-12-07T00:37:44Z
47722897757  723dc9e  success  2026-12-07T00:30:49Z
```

| Run | Commit | Scanned | Scan result | Build / Scan / Push |
|---|---|---|---|---|
| 47722897757 | `723dc9e` (PR #14, scan added) | my image (debian 13.8) | debian 0, 10 python-pkg targets 0 | success / success / success |
| 47723657756 | `d8a0b55` (PR #15, `image-ref: nginx:1.21`) | nginx:1.21 (debian 11.3) | `Total: 22 (CRITICAL: 22)`, `##[error]Process completed with exit code 1.` | success / **failure** / **skipped** |
| 47724285538 | `7d00e89` (PR #16, revert) | my image (debian 13.8) | debian 0, 10 python-pkg targets 0 | success / success / success |

Trivy version: the first run logged `found version: 0.76.0 for v0.76.0/Linux/ARM64` and saved it to the cache; the next two logged `Cache hit for: trivy-binary-v0.76.0-Linux-ARM64`.

Push lines from the two green runs:
```
723dc9e3820e7c67454db572efc3b4b7de4ba259: digest: sha256:3b2d7bab19e80b5f4a1367bae81bfb9e346c02a41b0eddb3b5dad82b88e5cdc8
latest: digest: sha256:3b2d7bab19e80b5f4a1367bae81bfb9e346c02a41b0eddb3b5dad82b88e5cdc8

7d00e897cb35c9f82eab85665743ad0c25ec335d: digest: sha256:4e3668ca0a510c6b509a0b0555aa70eb2f4626abb2e81bde3f14e09733a77e9d
latest: digest: sha256:4e3668ca0a510c6b509a0b0555aa70eb2f4626abb2e81bde3f14e09733a77e9d
```

**Screenshot:** the `build` job of run 47723657756 ("Merge pull request #15 from papap7/test/scan-blocks", run #18): failed in 39s, "Build" passed, "Run Trivy vulnerability scanner" failed after 22s, "Push" skipped, and the run has 1 error annotation.

![build job of run 47723657756: Build passed, Run Trivy vulnerability scanner failed, Push skipped](img/phase3-scan-blocks-push.png)

**What it proves:** the same workflow pushed when the scanned image was clean, failed the scan step with exit code 1 on 22 fixable CRITICALs, and then skipped the push. In each green run, both tags got one digest, so `docker push --all-tags` pushed the single image that was built and scanned on the runner, not a rebuild. The red-run count (22) matches the devbox baseline in 10a with the same flags and Trivy version.

### 10d. Nothing reached GHCR from the red run

**Commands** (on my Mac, from my Claude Code session, 2026-12-07, after run 47724285538; `$T` is an anonymous token as in section 6):
```
curl -s -H "Authorization: Bearer $T" https://ghcr.io/v2/papap7/devops-project/tags/list
curl -sI -H "Authorization: Bearer $T" -H "Accept: application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json" https://ghcr.io/v2/papap7/devops-project/manifests/<tag> | grep -i docker-content-digest
```

**Output:**
```
tags/list: 9 tags; includes 723dc9e3820e7c67454db572efc3b4b7de4ba259 and 7d00e897cb35c9f82eab85665743ad0c25ec335d; no tag starting with d8a0b55

latest                                    sha256:4e3668ca0a510c6b509a0b0555aa70eb2f4626abb2e81bde3f14e09733a77e9d
723dc9e3820e7c67454db572efc3b4b7de4ba259  sha256:3b2d7bab19e80b5f4a1367bae81bfb9e346c02a41b0eddb3b5dad82b88e5cdc8
7d00e897cb35c9f82eab85665743ad0c25ec335d  sha256:4e3668ca0a510c6b509a0b0555aa70eb2f4626abb2e81bde3f14e09733a77e9d
```
A digest check made between the red run and the merge of PR #16 also showed `latest` at `sha256:3b2d7bab…cdc8`.

**What it proves:** every green run on `main` pushes a tag named after its commit; the red run's commit `d8a0b55` has no tag on GHCR, and `latest` stayed at the first green run's digest until the next green run moved it to `4e3668ca…`. So a failed scan published nothing.

**Limits:** the gate blocks only fixable CRITICALs (`ignore-unfixed: true`), a choice I made so that a CRITICAL with no fix yet does not block every build. Trivy matches package versions against known CVEs, so it cannot find vulnerabilities nobody has reported yet, or bugs in my own code. Because the database changes daily, the same image can pass today and fail later.
