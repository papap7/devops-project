# devops-project

A self-directed learning project: a tested Flask app, packaged in Docker, built by GitHub Actions and deployed automatically to a Linux VM that I provision with code, with monitoring on top.

I am building it phase by phase to learn DevOps fundamentals, and I keep notes on everything that breaks in [`docs/incident-log.md`](docs/incident-log.md) (12 entries so far).

## Status (updated December 4, 2026)

| Phase | What | Status |
|---|---|---|
| 1 | Self-configuring server (cloud-init, Docker, UFW, SSH key) | Done ([evidence](docs/evidence/phase1.md)); also verified on AWS EC2 ([evidence](docs/evidence/ec2-raw.txt)) |
| 2 | Containerize the Flask app | Done ([evidence](docs/evidence/phase2.md)): pytest tests, non-root gunicorn image, runs on the VM with a restart policy, smoke test from my Mac returns 200 |
| 3 | CI with GitHub Actions (test, build, push to GHCR) | In progress, 6 of 11 items ([evidence](docs/evidence/phase3.md)): pytest gates every PR; after a merge to `main`, an arm64 image is built and pushed to GHCR with the commit SHA and `latest` tags; every action is pinned to a commit SHA and GitHub enforces it |
| 4 | Automated deployment (pull-based, health check, rollback) | Not started |
| 5 | Infrastructure as code with Terraform | Not started |
| 6 | Monitoring (Prometheus, Grafana), docs, demo | Not started |

Next in Phase 3: an image scan that fails the build on CRITICAL findings, a status badge, secret scanning (GitHub push protection and a pre-commit scanner), and two break-it experiments (a missing permission, invalid YAML). Phases 4 to 6 have no fixed end date.

## Architecture

**Built so far**
- **Server:** Ubuntu 24.04 VM on my Mac (Multipass, arm64), configured on first boot by `cloud-init.yaml`: Docker, Compose v2, SSH key login only, UFW allowing SSH from my Mac and port 80
- **App:** Flask served by gunicorn in a container (`python:3.15.2-slim`, non-root user), with `/`, `/health` and `/version` endpoints, published as `-p 80:5000 --restart unless-stopped`
- **CI test gate:** a GitHub Actions workflow runs pytest on every pull request and on `main`; a repository ruleset requires that check before anything merges into `main`
- **CI build:** after pytest passes on a push to `main`, a second job builds the image natively on GitHub's arm64 runner (`ubuntu-24.04-arm`) and pushes it to GitHub Container Registry as `ghcr.io/papap7/devops-project`, tagged with the full commit SHA and `latest`. The SHA is also baked into the image as the `COMMIT_SHA` environment variable, which `/version` returns. On pull requests the build job is skipped, so unreviewed code never reaches the registry

**Planned**
- **CI scan:** fail the build on CRITICAL image scan findings
- **CD:** a systemd timer on the VM pulls the new image, health-checks it and rolls back if it fails
- **IaC:** Terraform (Docker provider) manages the monitoring stack
- **Monitoring:** Prometheus, Grafana and cAdvisor with one tested alert rule

## Run the tests locally

```
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -v
```

This is the same command the CI workflow runs ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

## Branch protection: checking that the safety net works

I set up a ruleset to block failing pull requests, then opened a PR with a test broken on purpose (PR #4). The check went red, but GitHub still offered the merge button. The GitHub API listed no rules for `main`: the ruleset's target pattern was `refs/heads/"main"`, with the quote characters inside it, so it protected a branch literally named `"main"`. After I changed the target to the default branch, the same PR showed `mergeable_state: blocked`, and reverting the broken test unblocked it. See [Phase 3 evidence](docs/evidence/phase3.md) sections 2 to 4b and [incident #12](docs/incident-log.md).

## Pinned actions, enforced by GitHub

A version tag such as `v7` can be moved to different code, so every action in the workflow is pinned to a full 40-character commit SHA, with the version in a comment. I checked each SHA against its release tag with the GitHub API, then turned on the repository setting that requires full-SHA pins. To test it, I opened a PR that changed one action to `actions/setup-python@v7`: GitHub refused the action in "Set up job", before any step ran, and the PR stayed blocked. See [Phase 3 evidence](docs/evidence/phase3.md) section 9.

## Docker-published ports bypass UFW

UFW on the VM allows only SSH and port 80, yet a container published with `-p 8080:5000` was reachable from my Mac. Docker's own firewall rules forward the traffic to the container before UFW's incoming rules see it. Publishing on `127.0.0.1:8080:5000` instead kept the port local to the VM. The app on port 80 stays public on purpose; binding to localhost is the pattern for anything that should stay internal. See [Phase 1 evidence](docs/evidence/phase1.md) section 10.

## Why a local VM

I chose to run everything locally so the project costs nothing and does not depend on any cloud account. The pieces map to cloud services, and I will document that mapping in this README when the project is further along.

## Verified on AWS EC2

On November 11, 2026 I launched the same `cloud-init.yaml` (commit [`a988013`](https://github.com/papap7/devops-project/commit/a988013)) as EC2 user data. Nothing was done by hand after launch, and the instance was terminated after the test.

| Item | Result |
|---|---|
| Instance | `t4g.small` (AWS Graviton, arm64, 2 vCPU, 2 GiB), Ubuntu Server 24.04 LTS |
| Region | `ap-southeast-1` (Singapore) |
| Launch to cloud-init done | 110 s on EC2; 82.5 s on my local Multipass VM, same commit |
| Checks | `status: done` with no errors; `docker run hello-world` (arm64); UFW active; SSH key login works, password login refused |
| Network | The security group allows only SSH, only from my IP. UFW allows SSH and port 80 (for the app in later phases) and denies all other incoming traffic; port 80 is not reachable from outside because the security group does not open it |

![EC2 instance summary: t4g.small running in ap-southeast-1, no Elastic IP, no IAM role, IMDSv2 required](docs/evidence/img/aws-ec2-instance1.png)

Before the first launch I found that my UFW rule would have locked me out on EC2: it allowed SSH only from the VM's default gateway, which is my Mac on Multipass but the VPC router on EC2. The file now checks the platform with `cloud-init query v1.cloud_name` and, on AWS, leaves the source restriction to the security group. See [incident #6](docs/incident-log.md).

Evidence: [`docs/evidence/ec2-raw.txt`](docs/evidence/ec2-raw.txt) (all command output) and [`docs/evidence/img/`](docs/evidence/img/) (console screenshots).

## Repository layout

```
app/                  Flask app: /, /health, /version (Phase 2, done)
tests/                pytest tests for the app (Phase 2, done)
Dockerfile            Non-root gunicorn image (Phase 2, done)
cloud-init.yaml       Phase 1 (done)
.github/workflows/    ci.yml: pytest on PRs and main; arm64 image build and push to GHCR on main (Phase 3, in progress)
deploy/               Phase 4 (planned)
terraform/            Phase 5 (planned)
monitoring/           Phase 6 (planned)
docs/                 incident log and evidence for each phase
```

## Notes

- This is a learning project. Decisions and mistakes are documented rather than hidden.
- No secrets are stored in this repository.
- I used Claude (Anthropic's AI assistant) as a mentor and reviewer. I write the code, configuration and workflows myself; Claude helped draft parts of the documentation.
