# Phase 3 evidence: CI

**Status:** in progress. 1 of 11 definition-of-done items done: changes reach `main` through a PR with a required passing check (sections 4 and 4b). Sections 2 and 3 show that ruleset `protect-main` did not apply to `main` at first, so that item was only met after the target fix. Section 1 shows the test workflow running, section 2 a failing test turning the check red, section 3 the ruleset finding.

**Date started:** 2026-12-02 | **Host:** Mac (Apple Silicon); GitHub-hosted runner `ubuntu-latest`, Python 3.15.2

**Built from:** `.github/workflows/test.yml` at commit `c03d3e0`; ruleset `protect-main` (repo Settings, Rules; it is a GitHub setting, not a commit); sections 2 and 3: the broken test commit `249fae7` on branch `exp/failing-test` (PR #4, merged as `7116f03` after the revert `c60e797`; `tests/` and `app/` on `main` are unchanged by it)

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
