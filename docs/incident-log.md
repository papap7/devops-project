  # Incident log

Every failure I hit, newest first. One entry per incident. The goal is to show how I diagnose problems, so I write down what I tried and what was wrong, not just the fix.

| # | Date | Phase | Title | Time lost |
|---|------|-------|-------|-----------|
| 12 | 2026-12-02 | 3 | Experiment: the failing test turned the check red, but the ruleset target had quotes around main and protected nothing | not measured |
| 11 | 2026-12-02 | 3 | A docs-only test commit deleted the incident log index and merged because the check passed | not measured |
| 10 | 2026-11-30 | 2 | Experiment: forced OOM showed exit 137 but OOMKilled false | not measured |
| 9 | 2026-11-30 | 2 | Experiment: amd64 build on the arm64 devbox failed with exec format error | not measured |
| 8 | 2026-11-26 | 2 | pytest delenv got a second argument that was not a default value: KeyError | 15 min |
| 7 | 2026-11-26 | 2 | pytest assert compared the variable's name, not its value | 10 min |
| 6 | 2026-11-11 | 1 | Retyped EC2 firewall fix stopped first boot: CLOUD: parameter not set | 30 min |
| 5 | 2026-11-06 | 2 | flask --app app could not find the Flask application | 15 min |
| 4 | 2026-11-05 | 1 | Experiment: stopping docker.service did not stop Docker, the socket did | 30 min |
| 3 | 2026-11-04 | 1 | Experiment: invalid cloud-init.yaml still booted, status said done | 35 min |
| 2 | 2026-11-03 | 1 | Experiment: empty GATEWAY_IP stopped first boot, VM left without a firewall | 5 min |
| 1 | 2026-10-28 | 1 | runcmd script aborted, Docker never installed | 30 min |

---

## #12: Experiment: the failing test turned the check red, but the ruleset target had quotes around main and protected nothing
**Date:** 2026-12-02 | **Phase:** 3 | **Component:** GitHub ruleset `protect-main`, workflow `test.yml` | **Time lost:** not measured (deliberate experiment)

**This was a deliberate experiment.** I wanted to see the required `pytest` check stop a bad change. The check failed as expected, but the merge was not blocked by the ruleset, which is what I did not expect.

**Symptom:** after I pushed `exp/failing-test` and opened PR #4, the `pytest` check went red: `1 failed, 3 passed in 0.18s`, `AssertionError: assert '<p>Hello World!</p>' == '<p>Hello</p>'` at `tests/test_app.py:12`, `##[error]Process completed with exit code 1.` The merge box showed "All checks have failed" and a "Merge pull request" button that looked greyed out to me. The box did not show a message saying that merging is blocked. `gh api repos/papap7/devops-project/pulls/4` returned `mergeable: true` and `mergeable_state: unstable`.

**Diagnosis:** in order. (1) I changed the expected string on line 12 of `tests/test_app.py` from `<p>Hello World!</p>` to `<p>Hello</p>` and pushed. (2) The run failed in the step "Test with pytest"; since pytest ran, checkout, Python setup and the install had worked. Only `test_default_route` was FAILED. (3) The merge box and the API did not show a blocked merge, so I checked the ruleset. (4) `gh api repos/papap7/devops-project/rules/branches/main` returned an empty list, so no rule applied to `main`. (5) `gh api repos/papap7/devops-project/rulesets/<id>` showed `"enforcement":"active"`, an empty `bypass_actors` list, and `"include":["refs/heads/\"main\""]`. These API commands were run from my Claude Code session on my Mac. I did not click "Merge pull request", because a merge would have put a failing test on `main`.

**Root cause:** the ruleset's target pattern is `refs/heads/"main"`, with the quote characters inside it. It matches a branch literally named `"main"`, not `main`, so `protect-main` is active but protects nothing. The same reason explains incident #11: the ruleset was not what let that PR through. Why the quotes are in the field: when I filled in the branch targeting area I entered `"main"`, and the quote characters were saved as part of the pattern. The form accepted it without any warning, and the ruleset showed as active.

**Fix:** I corrected the target in Settings so it now includes the default branch (`~DEFAULT_BRANCH`) instead of the pattern with the quotes. `gh api repos/papap7/devops-project/rules/branches/main` now lists four rules (`deletion`, `non_fast_forward`, `pull_request`, `required_status_checks` on `pytest`). PR #4 changed from `mergeable_state: unstable` to `blocked`, and the merge box now shows a "Required" label on `pytest`, a greyed-out merge button and the tooltip "Merging is blocked due to failing merge requirements". I then reverted the broken test commit with `git revert --no-edit HEAD` (`c60e797`) and pushed; run `46767363373` succeeded on that commit and `mergeable_state` became `clean`. I merged PR #4 myself (merge commit `7116f03`) instead of closing it, before taking a screenshot of the green state. The net change to `tests/` and `app/` on `main` is zero, because the revert undid the break exactly.

**Prevention:** "enforcement: active" is not enough to know a ruleset protects a branch. After creating a ruleset, run `gh api repos/papap7/devops-project/rules/branches/main`: it lists the rules that apply to that branch, and an empty list means nothing protects it. Then test with a PR that should be blocked.

**Evidence:** [`docs/evidence/phase3.md`](evidence/phase3.md) sections 2, 3 and 4 (log excerpt, the API output, and the screenshots `img/phase3-before-fix-check-red.png` and `img/phase3-after-fix-merge-blocked.png`).

---

## #11: A docs-only test commit deleted the incident log index and merged because the check passed
**Date:** 2026-12-02 | **Phase:** 3 | **Component:** `docs/incident-log.md`, GitHub ruleset `protect-main` | **Time lost:** not measured

**Symptom:** my commit `ci: ruleset test` (`c2a7fe2`) printed `1 file changed, 1 insertion(+), 14 deletions(-)` for `docs/incident-log.md`. PR #2 passed the `pytest` check and merged. After that, `origin/main` had an incident log with no intro paragraph and no index table.

**Diagnosis:** in order, with the commands run from my Claude Code session on my Mac. (1) `git show c2a7fe2 --stat` showed that `docs/incident-log.md` was the only file changed (`15 +--------------`). (2) `git show c2a7fe2 -- docs/incident-log.md` showed the 14 removed lines: the intro paragraph and the whole table of incidents 1 to 10. (3) After `git fetch`, `git show origin/main:docs/incident-log.md` confirmed the damage was on `main`. (4) `gh api repos/papap7/devops-project/rulesets` showed `protect-main` with `"enforcement":"active"`. I first took that to mean the ruleset worked and the merge was allowed only because the check was green; incident #12 later showed the ruleset did not apply to `main` at all. (5) I had also reused `ci/test-job`, a branch PR #1 had already merged.

**Root cause:** I deleted those lines myself with the Backspace key while editing the file. The commit was named like a ruleset test, but its only change was a docs file, so the tests had nothing to fail on and the check was green. A green check only means the tests passed; it does not mean the change was right, and pytest cannot see a docs change. The deletion was not caught before the merge.

**Fix:** I made a new branch `ci/test-ruleset` from the updated `main` and restored the file. `git diff c03d3e0 HEAD` for that file printed nothing, so the content is identical to the version in commit `c03d3e0`, the last one before the deletion. I committed it as `da305ef` (`docs: restore incident log index`) and merged it through PR #3 (merge commit `4be7a18`). I did not rewrite history; the fix is a new commit.

**Prevention:** read `git diff --staged` before every commit. A test of a rule needs a change that the rule should react to, so a ruleset test must break a test, not edit a docs file. Start each piece of work on a new branch from the updated `main`, not on a branch that is already merged.

**Evidence:** commits `c2a7fe2` (the deletion) and `da305ef` (the restore), PR #2 and PR #3 on GitHub.

---

## #10: Experiment: forced OOM showed exit 137 but OOMKilled false
**Date:** 2026-11-30 | **Phase:** 2 | **Component:** Docker memory limit (`--memory`) | **Time lost:** not measured (deliberate experiment)

**This was a deliberate experiment on `devbox`, not a surprise failure.** I ran a container with a 64 MB limit and made it allocate about 500 MB.

**Symptom:** `docker run --name hog --memory 64m devops-project python -c "x = 'a' * 500000000"` returned to the prompt with no message and no traceback. `docker inspect` showed exit code `137`, but `OOMKilled` was `false`.

**Diagnosis:** in order. (1) My first `docker inspect -f '{{.State.ExitCode}}' '{{.State.OOMKilled}}' hog` printed `137` and then `error: no such object: {{.State.OOMKilled}}`. `--format` takes one template string, so the second quoted string was treated as a container name. (2) With both fields in one string I got `137 false`. (3) `docker inspect --format '{{.HostConfig.Memory}}' hog` printed `67108864`, so the 64 MiB limit was applied. (4) `sudo dmesg | grep -i -E "oom|killed process"` showed `python invoked oom-killer`, `CONSTRAINT_MEMCG`, `oom_memcg=/system.slice/docker-807aac88....scope` and `Memory cgroup out of memory: Killed process 40462 (python)` with `total-vm:501508kB` and `anon-rss:65024kB`. (5) As a contrast, `docker kill sleeper` on an idle container also gave `137 false`, and a second `dmesg` after it printed the same five lines, with no new entry.

**Root cause:** the program tried to build a string of about 500 MB with a limit of 64 MiB, and the kernel log shows a memory-cgroup OOM kill of a `python` process (`total-vm` about 490 MiB, `anon-rss` about 63.5 MiB, uid 1000). I did not compare the cgroup ID in that line with the ID of `hog`, but it is the only OOM kill in the log. Exit code 137 is 128 + 9, SIGKILL. Docker's `OOMKilled` field stayed `false` even though the kernel log shows an OOM kill. I do not know why. The `docker kill` run shows that the line `137 false` is the same for a different cause.

**Fix:** none needed, it was an experiment.

**Prevention:** exit code 137 only means SIGKILL (128 + 9); it does not say who sent it. Check `OOMKilled`, then the kernel log (`dmesg`). In this experiment `OOMKilled` was `false` while the kernel log showed an OOM kill, so `OOMKilled false` does not rule OOM out. A `docker kill` gives the same `137 false`, and the kernel log did not change after it.

**Evidence:** [`docs/evidence/phase2.md`](evidence/phase2.md) section 12 (commands, `inspect` lines, `dmesg` lines, the `sleeper` comparison).

---

## #9: Experiment: amd64 build on the arm64 devbox failed with exec format error
**Date:** 2026-11-30 | **Phase:** 2 | **Component:** Docker build (`--platform`) | **Time lost:** not measured (deliberate experiment)

**This was a deliberate experiment on `devbox`, not a surprise failure.** I built my own Dockerfile for the other CPU type to see the symptom.

**Symptom:** `docker build --platform linux/amd64 -t devops-project:amd64 .` stopped at step 4/6 (`RUN pip install ...`) with `exec /bin/sh: exec format error` and `exit code: 255`. Steps 1 to 3 (`FROM`, `WORKDIR`, `COPY`) had finished.

**Diagnosis:** I read the message from the first line. It names `/bin/sh`, not `pip` or my packages, so `requirements.txt` was not the problem. The same Dockerfile had built before without the flag (evidence section 6). The base layer hashes differed from that arm64 build, so the same tag `python:3.15.2-slim` had given different layers for the amd64 platform. `devbox` is arm64, and the arm64 image of this Dockerfile runs on it (evidence sections 6 to 10). The build got through steps 1 to 3 and failed at step 4, the first `RUN`.

**Root cause:** `--platform linux/amd64` made Docker use the amd64 version of the base image. Step 4 tried to start `/bin/sh` from that image, a program built for an amd64 CPU, on `devbox`'s arm64 CPU, and it failed with `exec format error`.

**Fix:** none needed, it was an experiment. Building without the flag uses the host's own architecture and works (evidence section 6).

**Prevention:** keep the image architecture the same as the server's. The Phase 3 plan is to build on `ubuntu-24.04-arm`, so the image stays arm64. When I see `exec format error`, the message names the program that could not start (`/bin/sh` here), and the architecture of the image is the first thing to check.

**Evidence:** [`docs/evidence/phase2.md`](evidence/phase2.md) section 11 (the full build output).

---

## #8: pytest delenv got a second argument that was not a default value: KeyError
**Date:** 2026-11-26 | **Phase:** 2 | **Component:** pytest (`monkeypatch.delenv`) | **Time lost:** 15 min (estimate: reading the traceback into pytest's own code took longer than the fix)

**Symptom:** `test_default_get_version` was reported as `FAILED` with `KeyError: 'COMMIT_SHA'`. The traceback pointed at my line `monkeypatch.delenv("COMMIT_SHA", "unkown")` (`tests/test_app.py:21`), not at an `assert`. The app was never called.

**Diagnosis:** the traceback went into pytest's own `monkeypatch.py` (`delenv`, then `delitem`). In `delitem` the local variables were printed: `name = 'COMMIT_SHA'` and `raising = 'unkown'`. So the text I meant as a default value had landed in a parameter called `raising`. The `delitem` docstring says it raises `KeyError` if the name does not exist, unless `raising` is set to False. `COMMIT_SHA` does not exist in my shell (evidence section 4: `echo $COMMIT_SHA` printed nothing), so there was nothing to delete, and a non-empty string counts as true.

**Root cause:** I read `delenv(name, "unkown")` as "remove it and use `unknown` as the fallback". The real signature is `delenv(name, raising=True)`: the second argument is a switch for whether a missing variable is an error. `delenv` only removes; the `"unknown"` fallback comes from `os.environ.get("COMMIT_SHA", "unknown")` in the app. This mistake depends on the environment: on a machine where `COMMIT_SHA` is set, the same line would have deleted it and the test would have passed.

**Fix:** `monkeypatch.delenv("COMMIT_SHA", raising=False)`, so a missing variable is not an error, and the test asserts `{"version": "unknown"}`, which is the app's default (evidence section 3).

**Prevention:** read the signature of a helper in the docs before passing a second argument, and name keyword arguments (`raising=False`) so the meaning is visible. A test that passes on one machine and fails on another depends on something outside the code; here, a variable in the shell. `delenv(..., raising=False)` makes the "variable is unset" test independent of the shell and of CI.

**Evidence:** [`docs/evidence/incident-8.txt`](evidence/incident-8.txt) (the traceback with the variables and the fixed line).

---

## #7: pytest assert compared the variable's name, not its value
**Date:** 2026-11-26 | **Phase:** 2 | **Component:** pytest (`assert`, `monkeypatch.setenv`) | **Time lost:** 10 min (estimate: the message was clear once I read actual vs expected)

**Symptom:** `test_get_version` was reported as `FAILED`: `AssertionError: assert {'version': 'unkown'} == {'version': 'COMMIT_SHA'}`, at `tests/test_app.py:18`.

**Diagnosis:** in pytest's `E` lines, the left side of `==` is what the app returned and the right side is what the test expected. The app returned `unkown`, the value I had set one line earlier with `setenv`, so the app was correct. The test expected the text `COMMIT_SHA`, which is the name of the variable, not its value. The `Full diff` section showed the same difference line by line.

**Root cause:** I put the variable's name in the expected result where the value I set should have been. Two smaller problems made it harder to see: `unkown` is a typo of `unknown`, and `unknown` is the app's default, so a test that sets that value cannot show whether the value came from the environment or from the fallback.

**Fix:** set a value that cannot be mistaken for the default (`random_number`) and assert the same value: `assert response.get_json() == {"version": "random_number"}`.

**Prevention:** use the exact same value in `setenv` and in the `assert`, and pick a value different from the app's default. Read pytest failures from the bottom: the `E` lines show actual vs expected. A test should also be able to fail: I changed an expected value on purpose later and confirmed it turned red (evidence section 5).

**Evidence:** [`docs/evidence/incident-7.txt`](evidence/incident-7.txt) (the failing output and the fixed lines).

---

## #6: Retyped EC2 firewall fix stopped first boot: CLOUD: parameter not set
**Date:** 2026-11-11 | **Phase:** 1 | **Component:** cloud-init (runcmd, POSIX sh), UFW | **Time lost:** 30 min

**Context:** before running `cloud-init.yaml` on AWS EC2 for the first time, I reviewed it for EC2 and found that my SSH rule would lock me out there. The rule allows SSH only from the VM's default gateway. On Multipass the gateway is my Mac, but in an AWS VPC it is the VPC router, and SSH from the internet keeps my home IP as the source. The rule would never match, so UFW's default deny would drop SSH. My `${GATEWAY_IP:?}` guard would not catch it, because the value is wrong, not empty. I did not launch the old file on EC2 to watch it fail; this part was found in review. The fix: read the platform with `cloud-init query v1.cloud_name`; on `aws`, allow 22/tcp in UFW and let the EC2 security group limit the source to my IP; everywhere else, keep the gateway rule. The failure below happened while I tested that fix locally.

**Symptom:** I typed the fix into `cloud-init.yaml` by hand and launched a throwaway VM (`devboxtest`). `/var/log/cloud-init-output.log` ended with `runcmd: 35: CLOUD: parameter not set`, then `Failed to run module scripts_user`. The last message from my script before it was `UFW setup starting...`, so the script stopped before `ufw --force enable`.

**Diagnosis:** the error names line 35 of the generated script, so I printed that part of it: `sudo sed -n '30,40p' /var/lib/cloud/instance/scripts/runcmd`. Line 35 was `$CLOUD=$(cloud-init query ...)`. I compared it with `git diff cloud-init.yaml`, which showed the same lines, so Multipass had not changed them: the mistake was in my file. Reviewing the diff line by line showed three more mistakes in the next two lines, and that `ssh_pwauth: false` was missing.

**Root cause:** four shell mistakes from retyping instead of copying:
1. `$CLOUD=...`: shell assigns with `CLOUD=...`. The `$` reads the variable instead, and with `set -u` reading an unset variable stops the script. This is the error I saw.
2. `echo 'CLOUD= $CLOUD'`: single quotes print `$CLOUD` literally. Double quotes expand it.
3. `[ $CLOUD = 'aws']`: `]` must be a separate word, so it needs a space before it. Without quotes, an empty `$CLOUD` would also break the test.
4. `] then`: `then` needs `;` or a new line before it. This is a parse error, so `sh` would not even have started the script once mistake 1 was fixed.

`cloud-init schema` could not catch any of these: the YAML was valid, and the script is just a string to it.

**Fix:** corrected the three lines (`CLOUD=$(...)`, `echo "Cloud= $CLOUD"`, `if [ "$CLOUD" = 'aws' ]; then`), added `ssh_pwauth: false`, deleted `devboxtest`, and committed the file as `a988013`. That commit then ran on AWS EC2 (`t4g.small`, `ap-southeast-1`): `status: done`, `extended_status: done`, no errors, and UFW showed the EC2 SSH rule. Details in the README section "Verified on AWS EC2".

**Prevention:** copy code changes instead of retyping them, then read `git diff` before launching. `cloud-init schema` checks the YAML only, so also check the shell: extract the `runcmd` script and run `sh -n` on it in the `lab` VM before every launch (this is the shell check I listed as a follow-up in #1). `set -u` did its job: like the guard in #2, it stopped the script before the firewall was enabled. A half-configured VM gets deleted and rebuilt, not patched. Firewall rules should not encode a guess about the network's shape; on a cloud, restrict SSH sources where the network is defined (the security group).

**Evidence:** [`docs/evidence/incident-6.txt`](evidence/incident-6.txt) (log tail, the generated script lines, the diff, the corrected lines and the EC2 result).

---

## #5: flask --app app could not find the Flask application
**Date:** 2026-11-06 | **Phase:** 2 | **Component:** Flask CLI (application discovery, Python imports) | **Time lost:** 15 min

**Symptom:** `flask --app app run` printed `Error: Failed to find Flask application or factory in module 'app'. Use 'app:name' to specify one.` The app code was in `app/app.py` and I ran the command from the repo root.

**Diagnosis:** Earlier in the same session, `flask` itself was `command not found` because the venv was not active in that terminal tab (no `(.venv)` in the prompt); activating it fixed that, and it is a separate problem. For this error I read the message, which says Flask imported a module called `app` and found no application in it. My layout has a **folder** `app/` containing a **file** `app.py`, so I checked what `--app app` would import. I then tried `flask app/app:app run`, which failed differently (`No such command 'app/app:app'`) because I had dropped the `--app` flag, so Flask read my string as a command name. The message `Use 'app:name'` pointed to the `module:variable` form.

**Root cause:** `--app app` makes Flask import the name `app`. From the repo root that name matches the folder `app/`, not the file inside it, and the folder has no Flask object. The Flask object is the variable `app` inside `app/app.py`. I checked this in the installed Flask source (`flask/cli.py`, `load_app` and `prepare_import`). `--app` is split at the colon. The part before it goes through `prepare_import`, which adds a folder to `sys.path` and returns a module name. For `--app app` it adds the repo root and returns `app`, which Python resolves to the folder `app/` (no `__init__.py`, so a namespace package), not to the file `app/app.py`. For `--app app/app:app` it adds the `app/` folder and returns `app`, which then resolves to `app/app.py`.

**Fix:** pointed Flask at the file and named the variable, with the flag in place: `flask --app app/app:app run`. The server started and `/health` returned 200.

**Prevention:** give `--app` an explicit `module:variable` so the folder and file cannot be confused, and check that the prompt shows `(.venv)` before running `flask`. The container will start gunicorn with a `module:variable` string too, so the same rule applies there. A folder and a file with the same name invite this mistake. Decision (2026-11-26, commit `36803e9`): I renamed `app/app.py` to `app/main.py`, so the folder is `app` and the file is `main`, and each name means one thing. I decided before the Dockerfile because the pytest import needed a name (`from app.main import app`). The Flask CLI form is now `--app app/main:app`, and gunicorn will take `app.main:app`.

**Evidence:** [`docs/evidence/incident-5.txt`](evidence/incident-5.txt) (the three error outputs and the working form).

---

## #4: Experiment: stopping docker.service did not stop Docker, the socket did
**Date:** 2026-11-05 | **Phase:** 1 | **Component:** systemd (docker.service, docker.socket) | **Time lost:** 30 min

**This was a deliberate experiment on a throwaway VM (`devboxtest`), not a surprise failure.** I stopped the Docker units in different combinations to see what `docker ps` does and what happens to containers with `--restart unless-stopped`.

**Symptom:** after `sudo systemctl stop docker.service`, `systemctl is-active docker.service` said `inactive`, but the next `docker ps` worked and the service was `active` again. Only after stopping both units did `docker ps` fail with `Cannot connect to the Docker daemon at unix:///var/run/docker.sock. Is the docker daemon running?`.

**Diagnosis:** Baseline: both units `active` and `enabled`, and `ss -xlnp` showed `/run/docker.sock` held by both `dockerd` and `systemd` (pid 1). Then, in order:
1. Stopped `docker.service` only. systemd warned `Stopping 'docker.service', but its triggering units are still active: docker.socket`. `docker ps` started the daemon again.
2. Stopped both units. `is-active` said `inactive` for both, `ss` showed no listener, and `docker ps` failed. `ls -l /var/run/docker.sock` still showed the socket file, so a leftover file does not mean something is listening.
3. Started both, then stopped `docker.socket` only. Afterwards both `docker` and `docker.socket` were `inactive` and `docker ps` failed, so stopping the socket also stopped the service. `systemctl cat docker.service` shows `Requires=docker.socket`, which explains it.
4. `is-enabled` stayed `enabled` for both units in every state.
5. Started two containers with `--restart unless-stopped`, stopped one by hand (`manual`), then stopped and started the Docker units. Only `keep` was running after the daemon came back.

**What I predicted wrong:** I predicted that stopping the socket would behave like stopping the service, with `docker ps` waking the daemon again. It does not, because with the socket stopped nothing listens on the path and nothing can start the daemon.

**Root cause:** Docker uses systemd socket activation. systemd owns the listening socket (`docker.socket`) and starts `docker.service` when a client connects, so stopping only the service is undone by the next `docker ps`. `docker.service` has `Requires=docker.socket`, so stopping the socket stops the service as well. `enabled` and `active` are separate: stopping a unit does not disable it, so it still comes up on the next boot. `unless-stopped` restarts a container when the daemon comes back, unless I stopped that container myself, which is why `manual` stayed `Exited` and `keep` came back.

**Fix:** nothing to fix, the system behaved as designed. I left the VM with both units started and removed the test containers (`keep`, `manual`).

**Prevention:** To stop Docker on purpose, stop `docker.socket` and `docker.service` together. Keeping it stopped across reboots is a separate step (`disable`). Do not use "`docker ps` works" as proof that nobody stopped Docker, because the socket can wake the service. In the Phase 4 deploy script, check the service state (`systemctl is-active docker`) separately from whether the API answers.

**Evidence:** [`docs/evidence/incident-4.txt`](evidence/incident-4.txt) (outputs from each step).

---

## #3: Experiment: invalid cloud-init.yaml still booted, status said done
**Date:** 2026-11-04 | **Phase:** 1 | **Component:** cloud-init (schema, user-data) | **Time lost:** 35 min

**This was a deliberate experiment on a throwaway VM (`devboxtest`), not a surprise failure.** First run: I changed the header `#cloud-config` to `# cloud-config` (with a space) and `package_update: true` to `package-update:` with `- true` underneath (hyphenated key, list instead of boolean). Second run: only the header change, to separate the two.

**My predictions:** the schema check would catch it, the launch would not fail, and `cloud-init status` would report a syntax error. The first two were right. The third was wrong.

**Symptom:** `multipass launch` printed `Launched: devboxtest`, and `cloud-init status --wait --long` returned `status: done` with `extended_status: degraded done`, `errors: []`, and a single `recoverable_errors` warning: `cloud-config failed schema validation!`. The runcmd script ran to the end: Docker and UFW were set up, and I could SSH in as `ubuntu` with my key and `id` showed the `docker` group.

**Diagnosis:** The warning told me to run `sudo cloud-init schema --system` inside the VM. That reported `package_update: [True] is not of type 'boolean'`. The key name in the message did not match what I typed (`package-update`), which showed that cloud-init treats the hyphenated key as `package_update`. The value `- true` made it a list, `[True]`, where a boolean is expected. `/var/log/cloud-init-output.log` had the same warning and showed the script finishing. For the header, I noticed on the first VM that `# cloud-config` had become `#cloud-config`. On the second run (header change only) I read `/var/lib/cloud/instance/user-data.txt` on the VM: it starts with `#cloud-config`, no space, so Multipass rewrote the file before cloud-init saw it. This run therefore never tested what cloud-init does with a wrong header. Multipass hides that mistake.

**Root cause:** Two separate things. (1) Schema validation in cloud-init is advisory: a wrong type is logged as a warning and the boot continues, so an invalid file produced a VM that looked healthy (`status: done`, `errors: []`). The only signal was `degraded done` and one line under `recoverable_errors`. A wrong type is also not a YAML syntax error, because the file was valid YAML. (2) Multipass parses and rewrites my YAML, so a bad header never reaches cloud-init.

**Fix:** Nothing to fix in the project. Cleanup after the experiment: restore `cloud-init.yaml` (`#cloud-config`, `package_update: true`), check that `git diff` is empty, and delete `devboxtest`. Nothing from the experiment is committed.

**Prevention:** `status: done` does not mean healthy. After every launch check `extended_status` and `recoverable_errors`, not only `status`. Validate the file before launching: running `cloud-init schema --config-file ... --annotate` in the existing `lab` VM rejected the broken file with `Invalid schema: user-data` and needed no new VM. Running the check on the Mac does not work: Homebrew has no `cloud-init` formula, and `pip install cloud-init` in a virtual environment (Python 3.15.2) fails with `ERROR: No matching distribution found for cloud-init (from versions: none)`. I did not find out whether the cause is the package, the platform or the new Python version. A later improvement is to run the same schema check in GitHub Actions on a Linux runner, so every push validates the file.

**Evidence:** [`docs/evidence/incident-3.txt`](evidence/incident-3.txt) (status output, schema error, SSH check, the `lab` check, the header check and the pip result).

---

## #2: Experiment: empty GATEWAY_IP stopped first boot, VM left without a firewall
**Date:** 2026-11-03 | **Phase:** 1 | **Component:** cloud-init (runcmd) | **Time lost:** 5 min

**This was a deliberate experiment on a throwaway VM (`devboxtest`), not a surprise failure.** I misspelled the variable on purpose (`GATEWY_IP=...` assigned, `GATEWAY_IP` read) to check that my guard and `set -eu` stop the script when something is wrong.

**Symptom:** `multipass launch` printed `Launched: devboxtest`, but `cloud-init status --wait --long` returned `status: error` with `scripts_user ... Runparts: 1 failures (runcmd)`. The VM booted and accepted connections as if nothing was wrong.

**Diagnosis:** Read the end of `/var/log/cloud-init-output.log`. It showed `FINISHED SETTING UP DOCKER.`, then `runcmd: 35: GATEWAY_IP: GATEWAY_IP is empty`, then the `scripts_user` warnings. `UFW setup starting...` never appeared, so the script stopped before the UFW block. Checked the VM: `docker --version` works, `ufw status verbose` says `Status: inactive`, and `ss -tlnp` shows sshd on port 22 with nothing filtering it. `dpkg -l ufw` shows the package installed (`ii`), but that comes from the base image, since my UFW install line never ran.

**Root cause:** the variable was assigned under one name and read under another. In POSIX sh an unset variable expands to an empty string, so without a check the next line would have run `ufw allow ... from  to any port 22` with the source missing. The message in the log is the text from my `${GATEWAY_IP:?...}` guard, so the guard is what stopped the script. (With `set -u` alone it would also have stopped, with a generic "parameter not set" message.)

**Fix:** No change to the guard. The script behaved as intended, and failing before `ufw --force enable` is the safe order. I reverted the deliberate typo in `cloud-init.yaml` (`GATEWY_IP` back to `GATEWAY_IP`) so it is never committed, and deleted `devboxtest`.

**Prevention:** `Launched:` only means the VM started, not that it is configured. Always run `cloud-init status --wait --long` after a launch and treat anything other than `status: done` as a broken VM. A failed first boot can leave a half-configured server (Docker installed, no firewall), and cloud-init does not run again, so delete and relaunch from the file instead of patching by hand. Keep the guard before any step that depends on a computed value.

**Evidence:** [`docs/evidence/incident-2.txt`](evidence/incident-2.txt) (status output, log tail, and the checks on the VM).

## #1: runcmd script aborted, Docker never installed
**Date:** 2026-10-28 | **Phase:** 1 | **Component:** cloud-init (runcmd) | **Time lost:** 30 min

**Symptom:** `cloud-init status` reported an error and the `scripts_user` module failed. Docker was not installed on the new VM.

**Diagnosis:** Ran `cloud-init status --format json`, then read `/var/log/cloud-init-output.log`. The log showed `runcmd: 2: set: Illegal option -o pipefail` followed by "Failed to run module scripts_user". `cloud-init schema --system` had passed, so the YAML was valid and the problem was inside the script.

**Root cause:** cloud-init runs `runcmd` scripts with `/bin/sh`, which is `dash` on Ubuntu. `dash` does not support `set -o pipefail`, so the script aborted on its first line.

**Fix:** Changed `set -euo pipefail` to `set -eu` (the script has no pipes, so nothing is lost for now). Deleted and relaunched the VM; first boot finished with `status: done` and no errors, and `docker version` and `docker compose version` work.

**Prevention:** `runcmd` is POSIX sh, not bash, so bash-only features need an explicit bash. Schema validation only checks the YAML, so always read `cloud-init-output.log` after a first boot. Follow-up idea: run a shell linter on the script before launching.

**Evidence:** [`docs/evidence/incident-1.txt`](evidence/incident-1.txt) (log lines saved from the failed boot).

---

## Template

Copy this block for each new incident and add a row to the table at the top.

### #N: Title
**Date:** YYYY-MM-DD | **Phase:** N | **Component:** ... | **Time lost:** ...

**Symptom:** what I saw

**Diagnosis:** which logs and commands, in order, including wrong guesses

**Root cause:** the actual reason

**Fix:** what I changed

**Prevention:** what stops it from happening again

**Evidence:** link to saved output
