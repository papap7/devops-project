# Phase 2 evidence: containerize the Flask app

**Status:** done. Sections 1-4 cover the app running locally on my Mac, section 5 the pytest tests, sections 6-10 the image built and run on `devbox` and the smoke test from my Mac, and sections 11-12 the two experiments (wrong architecture, forced OOM).

**Date started:** 2026-11-06 | **Host:** Mac (Apple Silicon), Python 3.15.2, Flask 3.1.3

**Built from:** sections 1-4: `app/app.py` at commit `fb4f6de` (the file was renamed to `app/main.py` in `36803e9`); section 5: `tests/test_app.py` at commit `328dd9a`; sections 6-12: `Dockerfile` and `.dockerignore` at commit `9ed1037` and `requirements.txt` at `5b18ba3`, cloned from GitHub into `~/devops-project` on `devbox` (the `.dockerignore` pattern change is in `f049528`)

---

## 1. App runs locally and answers on `/`

**Claim:** the Flask app starts and `/` returns 200 with valid HTML.

**Command:**
```
flask --app app/app:app run
curl -i http://127.0.0.1:5000/
```

**Output:**
```
(.venv) jhonpaulotenorio@Paulos-MacBook-Air devops-project % curl -i http://127.0.0.1:5000/      
HTTP/1.1 200 OK
Server: Werkzeug/3.1.9 Python/3.15.2
Date: Fri, 06 Nov 2026 01:05:18 GMT
Content-Type: text/html; charset=utf-8
Content-Length: 19
Connection: close

<p>Hello World!</p>%
```

## 2. `/health`

**Claim:** `/health` returns 200 with a JSON body a script can read.

**Command:**
```
curl -i http://127.0.0.1:5000/health
```

**Output:**
```
HTTP/1.1 200 OK
Server: Werkzeug/3.1.9 Python/3.15.2
Date: Fri, 06 Nov 2026 00:03:01 GMT
Content-Type: application/json
Content-Length: 16
Connection: close

{"status":"ok"}
```

**Notes:** the development server is only used here. The container will use gunicorn.

## 3. `/version` when `COMMIT_SHA` is not set

**Claim:** `/version` returns a placeholder instead of crashing.

**Command:**
```
curl -i http://127.0.0.1:5000/version
```

**Output:**
```
HTTP/1.1 200 OK
Server: Werkzeug/3.1.9 Python/3.15.2
Date: Fri, 06 Nov 2026 00:39:38 GMT
Content-Type: application/json
Content-Length: 22
Connection: close

{"version":"unknown"}
```

**Notes:** `os.environ.get("COMMIT_SHA", "unknown")`. It stays 200 because the request succeeded; the deploy script (Phase 4) compares the value with the expected SHA, so `unknown` makes that check fail.

## 4. `/version` when `COMMIT_SHA` is set

**Claim:** `/version` returns the value of the environment variable.

**Command:**
```
COMMIT_SHA=63ceba5 flask --app app/app:app run
curl -i http://127.0.0.1:5000/version
```

**Output:**
```
HTTP/1.1 200 OK
Server: Werkzeug/3.1.9 Python/3.15.2
Date: Fri, 06 Nov 2026 01:18:19 GMT
Content-Type: application/json
Content-Length: 22
Connection: close

{"version":"63ceba5"}
```

**Notes:** the variable is set for that one server process only. `63ceba5` is a real commit of this repo, used as a realistic test value. After stopping the server and starting it again without the variable, the same `curl -i` returned `{"version":"unknown"}` (section 3), so the value comes from the environment and not from the code. `echo $COMMIT_SHA` printed nothing, which confirms the variable is not set in my shell.

## 5. pytest test for all three endpoints

**Built from:** `tests/test_app.py` at commit `328dd9a`, testing `app/main.py` (renamed from `app/app.py` in `36803e9`, which resolves the open decision in incident #5; the commands in sections 1-4 show the old name because they record what I ran then).

**Claim:** four tests cover `/`, `/health`, and `/version` with `COMMIT_SHA` set and unset, and all of them pass. The exit code is 0, which is what CI will read in Phase 3.

**Command:**
```
.venv/bin/python -m pytest -v && echo $?
```

**Output:**
```
============================= test session starts ==============================
platform darwin -- Python 3.15.2, pytest-9.2.0, pluggy-1.7.0 -- /Users/jhonpaulotenorio/Documents/Projects/devops-project/.venv/bin/python
cachedir: .pytest_cache
rootdir: /Users/jhonpaulotenorio/Documents/Projects/devops-project
collecting ... collected 4 items

tests/test_app.py::test_default_route PASSED                             [ 25%]
tests/test_app.py::test_health_status PASSED                             [ 50%]
tests/test_app.py::test_get_version PASSED                               [ 75%]
tests/test_app.py::test_default_get_version PASSED                       [100%]

============================== 4 passed in 0.04s ===============================
0
```

**What it proves:** the three routes return what the smoke tests in sections 1-4 showed by hand, and the `/version` tests do not depend on my shell, because `monkeypatch` sets and removes `COMMIT_SHA` for each test only.

### 5a. Break-it: the test can fail

**Claim:** the `/` test fails when the expected text is wrong, so a green run means something. I changed the expected string on line 12 to `'<p>Hello</p>'`, ran pytest, then restored it.

**Output (failing test only):**
```
tests/test_app.py::test_default_route FAILED                             [ 25%]
E       AssertionError: assert '<p>Hello World!</p>' == '<p>Hello</p>'
E         - <p>Hello</p>
E         + <p>Hello World!</p>
E         ?         +++++++
========================= 1 failed, 3 passed in 0.07s ==========================
```

**What it proves:** the left side of `==` is what the app returned and the right side is what the test expected. My first version of this assert only checked that the body was not empty, which would have passed on any text.

### 5b. Break-it: a test finds its fixture by name only

**Claim:** I renamed the fixture function `client` to `my_client` and left the tests asking for `client`. All four tests turned `ERROR` before their bodies ran.

**Output (first test only):**
```
tests/test_app.py::test_default_route ERROR                              [ 25%]
ERROR at setup of test_default_route
E       fixture 'client' not found
>       available fixtures: cache, capfd, ..., monkeypatch, my_client, ...
============================== 4 errors in 0.05s ===============================
```

**What it proves:** the link between a test and its fixture is the parameter name. `ERROR at setup` means the test never ran, which is different from `FAILED`, where the test body ran and an `assert` was false. I restored the name afterwards and got the 4 passed run above.

**Incidents from writing these tests:** [#7](../incident-log.md) (assert compared the name instead of the value) and [#8](../incident-log.md) (`delenv` second argument).

## 6. The image builds on `devbox` (arm64)

**Built from:** commit `9ed1037`, cloned into `~/devops-project` on `devbox`. I first tagged the image `hello-world`, then used the name `devops-project` for the same image (ID `0079b5463b21`, visible in `docker history` and `docker images`).

**Claim:** the Dockerfile builds on `python:3.15.2-slim`, the pinned packages install, the image contains only `requirements.txt` and `app/main.py` under `/usr/src/devops-project`, and the base is arm64.

**Command:**
```
docker build -t hello-world .
docker run --rm hello-world ls -R /usr/src/devops-project
docker history hello-world
docker images
```

**Output:**
```
ubuntu@devbox:~/devops-project$ docker build -t hello-world .
[+] Building 10.7s (11/11) FINISHED                                 docker:default
 => [internal] load build definition from Dockerfile                          0.0s
 => => transferring dockerfile: 332B                                          0.0s
 => [internal] load metadata for docker.io/library/python:3.15.2-slim         2.4s
 => [internal] load .dockerignore                                             0.0s
 => => transferring context: 134B                                             0.0s
 => [1/6] FROM docker.io/library/python:3.15.2-slim@sha256:08a4c22c92b79ec82  5.3s
 => => resolve docker.io/library/python:3.15.2-slim@sha256:08a4c22c92b79ec82  0.0s
 => => sha256:440e104a19d841585d900515ed1aefe8e8352c803660 13.06MB / 13.06MB  2.3s
 => => sha256:45f35e7f171274dd01bab6b78dddca2cbece6db4610022 1.27MB / 1.27MB  1.4s
 => => sha256:46a35fe74c03f6199211ef4755fb396d25efb3ec165f412b28 249B / 249B  0.2s
 => => sha256:48fb00926fe468d83ca04ee6775f36350d17e0f328df 30.20MB / 30.20MB  4.6s
 => => extracting sha256:48fb00926fe468d83ca04ee6775f36350d17e0f328dfcb03aad  0.3s
 => => extracting sha256:45f35e7f171274dd01bab6b78dddca2cbece6db461002248a33  0.0s
 => => extracting sha256:440e104a19d841585d900515ed1aefe8e8352c8036608f24b79  0.3s
 => => extracting sha256:46a35fe74c03f6199211ef4755fb396d25efb3ec165f412b286  0.0s
 => [internal] load build context                                             0.0s
 => => transferring context: 450B                                             0.0s
 => [2/6] WORKDIR /usr/src/devops-project                                     0.1s
 => [3/6] COPY requirements.txt /usr/src/devops-project/                      0.0s
 => [4/6] RUN pip install --no-cache-dir -r requirements.txt                  1.7s
 => [5/6] RUN useradd -m appuser                                              0.1s
 => [6/6] COPY app/ /usr/src/devops-project/app/                              0.0s
 => exporting to image                                                        1.1s
 => => exporting layers                                                       0.4s
 => => exporting manifest sha256:cddd5e2bb81397f224ac66887888941aa9c37b2c8fc  0.0s
 => => exporting config sha256:9efd51a6fdad7aeff5b65cb77f3ce9b0139c74a688521  0.0s
 => => exporting attestation manifest sha256:c57c0d2260080b179b2dfb0ef903def  0.0s
 => => exporting manifest list sha256:0079b5463b21e0a125a0ad034089dbfdb50f55  0.0s
 => => naming to docker.io/library/hello-world:latest                         0.0s
 => => unpacking to docker.io/library/hello-world:latest                      0.7s
ubuntu@devbox:~/devops-project$ docker run --rm hello-world ls -R /usr/src/devops-project
/usr/src/devops-project:
app
requirements.txt

/usr/src/devops-project/app:
main.py
ubuntu@devbox:~/devops-project$ docker history hello-world
IMAGE          CREATED         CREATED BY                                      SIZE      COMMENT
0079b5463b21   2 minutes ago   CMD ["gunicorn" "--bind" "0.0.0.0:5000" "app…   0B        buildkit.dockerfile.v0
<missing>      2 minutes ago   COPY app/ /usr/src/devops-project/app/ # bui…   24.6kB    buildkit.dockerfile.v0
<missing>      2 minutes ago   USER appuser                                    0B        buildkit.dockerfile.v0
<missing>      2 minutes ago   RUN /bin/sh -c useradd -m appuser # buildkit    69.6kB    buildkit.dockerfile.v0
<missing>      2 minutes ago   RUN /bin/sh -c pip install --no-cache-dir -r…   20.2MB    buildkit.dockerfile.v0
<missing>      2 minutes ago   COPY requirements.txt /usr/src/devops-project…   20.5kB    buildkit.dockerfile.v0
<missing>      2 minutes ago   WORKDIR /usr/src/devops-project                 16.4kB    buildkit.dockerfile.v0
<missing>      5 days ago      CMD ["python3"]                                 0B        buildkit.dockerfile.v0
<missing>      5 days ago      RUN /bin/sh -c set -eux;  for src in idle3 p…   16.4kB    buildkit.dockerfile.v0
<missing>      5 days ago      RUN /bin/sh -c set -eux;   savedAptMark="$(a…   48.3MB    buildkit.dockerfile.v0
<missing>      5 days ago      ENV PYTHON_SHA256=8b5536d280142ecf6cdfe15d12…   0B        buildkit.dockerfile.v0
<missing>      5 days ago      ENV PYTHON_VERSION=3.15.2                       0B        buildkit.dockerfile.v0
<missing>      5 days ago      RUN /bin/sh -c set -eux;  apt-get update;  a…   4.98MB    buildkit.dockerfile.v0
<missing>      5 days ago      ENV LANG=C.UTF-8                                0B        buildkit.dockerfile.v0
<missing>      5 days ago      ENV PATH=/usr/local/bin:/usr/local/sbin:/usr…   0B        buildkit.dockerfile.v0
<missing>      6 days ago      # debian.sh --arch 'arm64' out/ 'trixie' '@1…   110MB     debuerreotype 0.17
ubuntu@devbox:~/devops-project$ docker images
                                                                    i Info →   U  In Use
IMAGE                   ID             DISK USAGE   CONTENT SIZE   EXTRA
devops-project:latest   0079b5463b21        234MB         50.8MB    U
hello-demo-2:latest     6b536d48df4e       13.6MB          4.1MB
hello-demo:latest       baea778dbee0       13.6MB          4.1MB
```

**What it proves:** all 11 build steps finished, with the base image pinned to `python:3.15.2-slim` (`PYTHON_VERSION=3.15.2` in the history). The `ls -R` shows `app/main.py` and `requirements.txt` under `/usr/src/devops-project` (gunicorn serves `app.main:app` in sections 8 and 10). The base layer line `debian.sh --arch 'arm64' ... 'trixie'` shows the image is arm64 on Debian trixie. The `pip install` layer (20.2MB) and the `COPY app/` layer (24.6kB) are separate layers. `hello-demo` and `hello-demo-2` in `docker images` are demo images from my Dockerfile practice.

## 7. `.dockerignore`

**Claim:** the build read `.dockerignore`, and the image holds only `requirements.txt` and `app/main.py` (section 6).

**Command:** (the build output is in section 6; this is the file after I changed one line)
```
cat .dockerignore
```

**Output:**
```
.venv/
.git/
tests/
docs/
.claude/
**/__pycache__/
.pytest_cache/
terraform/
cloud-init.yaml
```

**Notes:** the build in section 6 used the version from `9ed1037`, where that line was `app/__pycache__/`. I changed it to `**/__pycache__/` in commit `f049528`, so the pattern also matches `__pycache__` folders at any depth.

**What it proves:** the build log in section 6 has the steps `[internal] load .dockerignore` and `[internal] load build context` (`transferring context: 450B`), so the build read the file. Section 6 alone does not show that a pattern removed a file: the Dockerfile only copies `requirements.txt` and `app/`, and no `__pycache__` file is tracked in git, so the clone had none to remove. Section 7a tests that.

### 7a. Test: which patterns remove files from what `COPY app/` copies

**Claim:** a line in `.dockerignore` removes the matching files from the build, the line `app/__pycache__/` matches only that one folder, and the line `**/__pycache__/` also matches a `__pycache__` folder one level deeper.

**Setup:** in the clone on `devbox`, `git pull` said `Already up to date` (the clone was at `9ed1037`; `f049528` was only on my Mac and not pushed). I created two junk `.pyc` files, `app/__pycache__/junk1.pyc` and `app/sub/__pycache__/junk2.pyc`, and built three times with a different `.dockerignore` line each time, editing the file with `nano` between builds:

| Build | Tag | `.dockerignore` line |
|---|---|---|
| 1 | `ignoretest` | `app/__pycache__/` (as cloned from `9ed1037`) |
| 2 | `ignoretest-1` | `**/__pycache__/` |
| 3 | `ignoretest-2` | the line removed (control) |

**Command:** (the same two commands each time, with the tag changed)
```
docker build -t <tag> .
docker run --rm <tag> find /usr/src/devops-project -name "*.pyc"
```

**Output:** (the `docker rmi` and `docker images` commands I ran between build 1 and build 2 are left out)
```
ubuntu@devbox:~/devops-project$ docker build -t ignoretest .
[+] Building 0.2s (11/11) FINISHED                                               docker:default
 => [internal] load build definition from Dockerfile                                       0.0s
 => => transferring dockerfile: 332B                                                       0.0s
 => [internal] load metadata for docker.io/library/python:3.15.2-slim                      0.0s
 => [internal] load .dockerignore                                                          0.0s
 => => transferring context: 134B                                                          0.0s
 => [1/6] FROM docker.io/library/python:3.15.2-slim@sha256:08a4c22c92b79ec821a7ad49768480  0.0s
 => => resolve docker.io/library/python:3.15.2-slim@sha256:08a4c22c92b79ec821a7ad49768480  0.0s
 => [internal] load build context                                                          0.0s
 => => transferring context: 207B                                                          0.0s
 => CACHED [2/6] WORKDIR /usr/src/devops-project                                           0.0s
 => CACHED [3/6] COPY requirements.txt /usr/src/devops-project/                            0.0s
 => CACHED [4/6] RUN pip install --no-cache-dir -r requirements.txt                        0.0s
 => CACHED [5/6] RUN useradd -m appuser                                                    0.0s
 => [6/6] COPY app/ /usr/src/devops-project/app/                                           0.0s
 => exporting to image                                                                     0.1s
 => => exporting layers                                                                    0.0s
 => => exporting manifest sha256:c80ac64aa7a6efd302ac63672f8de90c22655b32f4a4f045ba504af1  0.0s
 => => exporting config sha256:0f61e961dbab16610a480bea7806cb58641127979072c713b07fb5ead5  0.0s
 => => exporting attestation manifest sha256:d7333ebefe922bf7dba44f08743739d002d9a2de9f9c  0.0s
 => => exporting manifest list sha256:de74c5c3182bed3dbc2c5dd5179a3c57e47cf15bc895b6745c1  0.0s
 => => naming to docker.io/library/ignoretest:latest                                       0.0s
 => => unpacking to docker.io/library/ignoretest:latest                                    0.0s
ubuntu@devbox:~/devops-project$ docker run --rm ignoretest find /usr/src/devops-project -name "*.pyc"
/usr/src/devops-project/app/sub/__pycache__/junk2.pyc
ubuntu@devbox:~/devops-project$ docker build -t ignoretest-1 .
[+] Building 0.1s (11/11) FINISHED                                               docker:default
 => [internal] load build definition from Dockerfile                                       0.0s
 => => transferring dockerfile: 332B                                                       0.0s
 => [internal] load metadata for docker.io/library/python:3.15.2-slim                      0.0s
 => [internal] load .dockerignore                                                          0.0s
 => => transferring context: 133B                                                          0.0s
 => [1/6] FROM docker.io/library/python:3.15.2-slim@sha256:08a4c22c92b79ec821a7ad49768480  0.0s
 => => resolve docker.io/library/python:3.15.2-slim@sha256:08a4c22c92b79ec821a7ad49768480  0.0s
 => [internal] load build context                                                          0.0s
 => => transferring context: 118B                                                          0.0s
 => CACHED [2/6] WORKDIR /usr/src/devops-project                                           0.0s
 => CACHED [3/6] COPY requirements.txt /usr/src/devops-project/                            0.0s
 => CACHED [4/6] RUN pip install --no-cache-dir -r requirements.txt                        0.0s
 => CACHED [5/6] RUN useradd -m appuser                                                    0.0s
 => [6/6] COPY app/ /usr/src/devops-project/app/                                           0.0s
 => exporting to image                                                                     0.1s
 => => exporting layers                                                                    0.0s
 => => exporting manifest sha256:7b62307fe7b83cf90113bfc58d9975e02003484daa34fd8b081a7148  0.0s
 => => exporting config sha256:1573785381c8e0faffbfa88dcba59f33458f2d8865525a9807d37fa203  0.0s
 => => exporting attestation manifest sha256:4d95b61ee0376d09d1a8db2c1f0ddc00cf3ad089463c  0.0s
 => => exporting manifest list sha256:8fdfa54f817b30cab13b7548321e79da963448a0808def351f9  0.0s
 => => naming to docker.io/library/ignoretest-1:latest                                     0.0s
 => => unpacking to docker.io/library/ignoretest-1:latest                                  0.0s
ubuntu@devbox:~/devops-project$ docker run --rm ignoretest-1 find /usr/src/devops-project -name "*.pyc"
ubuntu@devbox:~/devops-project$ docker build -t ignoretest-2 .
[+] Building 0.1s (11/11) FINISHED                                               docker:default
 => [internal] load build definition from Dockerfile                                       0.0s
 => => transferring dockerfile: 332B                                                       0.0s
 => [internal] load metadata for docker.io/library/python:3.15.2-slim                      0.0s
 => [internal] load .dockerignore                                                          0.0s
 => => transferring context: 117B                                                          0.0s
 => [1/6] FROM docker.io/library/python:3.15.2-slim@sha256:08a4c22c92b79ec821a7ad49768480  0.0s
 => => resolve docker.io/library/python:3.15.2-slim@sha256:08a4c22c92b79ec821a7ad49768480  0.0s
 => [internal] load build context                                                          0.0s
 => => transferring context: 288B                                                          0.0s
 => CACHED [2/6] WORKDIR /usr/src/devops-project                                           0.0s
 => CACHED [3/6] COPY requirements.txt /usr/src/devops-project/                            0.0s
 => CACHED [4/6] RUN pip install --no-cache-dir -r requirements.txt                        0.0s
 => CACHED [5/6] RUN useradd -m appuser                                                    0.0s
 => [6/6] COPY app/ /usr/src/devops-project/app/                                           0.0s
 => exporting to image                                                                     0.1s
 => => exporting layers                                                                    0.0s
 => => exporting manifest sha256:f425bdfd0763734ce30fc7977b42f229750c69f7f5d80a1280e59835  0.0s
 => => exporting config sha256:6b096d01e166fcd127ae1909ad0bd7d9ca73056d90c86c9110d1f93f07  0.0s
 => => exporting attestation manifest sha256:218a08c1eeab853e9db16293aee38c60036c83bd192e  0.0s
 => => exporting manifest list sha256:1d638cd32468dc5b5f0bca4d15649f44136026e0176bdb9091a  0.0s
 => => naming to docker.io/library/ignoretest-2:latest                                     0.0s
 => => unpacking to docker.io/library/ignoretest-2:latest                                  0.0s
ubuntu@devbox:~/devops-project$ docker run --rm ignoretest-2 find /usr/src/devops-project -name "*.pyc"
/usr/src/devops-project/app/sub/__pycache__/junk2.pyc
/usr/src/devops-project/app/__pycache__/junk1.pyc
```

**What it proves:** with the line removed (build 3, the control), both junk files are in the image, so without the line `COPY app/` copies them. With `**/__pycache__/` (build 2) neither is in the image, and the build context was the smallest of the three (118B, against 207B and 288B). With `app/__pycache__/` (build 1) only `app/sub/__pycache__/junk2.pyc` is left: that line removed the file in `app/__pycache__/` and not the one in `app/sub/__pycache__/`. So an exact path matches only that path, and `**/__pycache__/` also matches the deeper folder. In all three builds steps 2 to 5, including `pip install`, are `CACHED` and only `[6/6] COPY app/` ran. The `.dockerignore` size shown in the log was 134B, 133B and 117B.

## 8. The container runs on `devbox` with `-p 80:5000` and `--restart unless-stopped`

**Claim:** the container starts, port 80 on `devbox` maps to port 5000 in the container, and gunicorn listens on `0.0.0.0:5000`.

**Command:**
```
docker ps
docker run -d --name project -p 80:5000 --restart unless-stopped devops-project
docker ps
docker logs devops-project
docker logs project
docker inspect --format '{{.HostConfig.RestartPolicy.Name}}' project
```

**Output:**
```
ubuntu@devbox:~/devops-project$ docker ps
CONTAINER ID   IMAGE     COMMAND   CREATED   STATUS    PORTS     NAMES
ubuntu@devbox:~/devops-project$ docker run -d --name project -p 80:5000 --restart unless-stopped devops-project
a253bf7a87e197244eb7bac5240c98efb5438b4d75fc7dbd1db96244731b7f10
ubuntu@devbox:~/devops-project$ docker ps
CONTAINER ID   IMAGE            COMMAND                  CREATED          STATUS         PORTS                                     NAMES
a253bf7a87e1   devops-project   "gunicorn --bind 0.0…"   10 seconds ago   Up 9 seconds   0.0.0.0:80->5000/tcp, [::]:80->5000/tcp   project
ubuntu@devbox:~/devops-project$ docker logs devops-project
Error response from daemon: No such container: devops-project
ubuntu@devbox:~/devops-project$ docker logs project
[2026-11-30 13:40:52 +0000] [1] [INFO] Starting gunicorn 27.0.1
[2026-11-30 13:40:52 +0000] [1] [INFO] Listening at: http://0.0.0.0:5000 (1)
[2026-11-30 13:40:52 +0000] [1] [INFO] Using worker: sync
[2026-11-30 13:40:52 +0000] [7] [INFO] Booting worker with pid: 7
[2026-11-30 13:40:52 +0000] [1] [INFO] Control socket listening at /home/appuser/.gunicorn/gunicorn.ctl
ubuntu@devbox:~/devops-project$ docker inspect --format '{{.HostConfig.RestartPolicy.Name}}' project
unless-stopped
```

**Notes:** `docker logs devops-project` failed because `devops-project` is the image name; the container name is `project` (from `--name`).
**What it proves:** `docker ps` shows `0.0.0.0:80->5000/tcp`, the mapping from the Phase 2 goal, and the container as `Up`. `docker inspect` shows the restart policy of the container as `unless-stopped`. The log shows gunicorn `Listening at: http://0.0.0.0:5000`, so it is bound to all of the container's addresses. Its control socket is at `/home/appuser/.gunicorn/gunicorn.ctl`, inside the home folder of `appuser`.

## 9. The container runs as a non-root user

**Claim:** processes in the image run as `appuser`, not root.

**Command:**
```
docker run --rm devops-project id
```

**Output:**
```
uid=1000(appuser) gid=1000(appuser) groups=1000(appuser)
```

**What it proves:** the `USER appuser` line in the Dockerfile works. The UID is 1000, not 0 (root).

## 10. Smoke test from my Mac

**Claim:** a `curl` from my Mac to `devbox` on port 80 reaches the Flask routes in the container and returns 200.

**Command (on my Mac):**
```
curl -i http://192.168.252.7/
curl -i http://192.168.252.7/health
curl -i http://192.168.252.7/version
```

**Output:**
```
HTTP/1.1 200 OK
Server: gunicorn
Date: Mon, 30 Nov 2026 13:47:44 GMT
Connection: close
Content-Type: text/html; charset=utf-8
Content-Length: 19

<p>Hello World!</p>%

HTTP/1.1 200 OK
Server: gunicorn
Date: Mon, 30 Nov 2026 13:47:47 GMT
Connection: close
Content-Type: application/json
Content-Length: 16

{"status":"ok"}

HTTP/1.1 200 OK
Server: gunicorn
Date: Mon, 30 Nov 2026 13:47:50 GMT
Connection: close
Content-Type: application/json
Content-Length: 22

{"version":"unknown"}
```

**Notes:** `192.168.252.7` was `devbox`'s IP at that time (it can change). `/version` returns `unknown`, which is what the app returns when `COMMIT_SHA` is not set (section 3); I did not pass `COMMIT_SHA` to `docker run`.

**What it proves:** the whole path works: my Mac, the Multipass network, `devbox` port 80, Docker's mapping to port 5000, gunicorn (`Server: gunicorn`), Flask. All three routes answer 200.

## 11. Experiment: wrong-architecture image

**Claim:** building the same Dockerfile for amd64 on the arm64 `devbox` fails at the first `RUN` step, with `exec format error`.

**Command:**
```
docker build --platform linux/amd64 -t devops-project:amd64 .
```

**Output:**
```
ubuntu@devbox:~/devops-project$ docker build --platform linux/amd64 -t devops-project:amd64 .
[+] Building 7.3s (8/10)                                                     docker:default
 => [internal] load build definition from Dockerfile                                   0.0s
 => => transferring dockerfile: 332B                                                   0.0s
 => [internal] load metadata for docker.io/library/python:3.15.2-slim                  2.3s
 => [internal] load .dockerignore                                                      0.0s
 => => transferring context: 134B                                                      0.0s
 => [1/6] FROM docker.io/library/python:3.15.2-slim@sha256:08a4c22c92b79ec821a7ad4976  4.7s
 => => resolve docker.io/library/python:3.15.2-slim@sha256:08a4c22c92b79ec821a7ad4976  0.0s
 => => sha256:56ea9ca2dc43dac76e7b3da138ffcba0b60a2bc456f9262be9e1c 13.16MB / 13.16MB  3.0s
 => => sha256:40748add9f4f6f944f334cbfc286590d6e93f60fb06f6ee7ffa1b 29.84MB / 29.84MB  4.1s
 => => sha256:f27677aa9900574e8590bf720b786f8967d88729197d0238afb6185 1.29MB / 1.29MB  1.4s
 => => sha256:95e91f534ac477f7a5ae3f1e6ac6b1a3a1f5b3287127d83f09b2ec456e2 249B / 249B  0.2s
 => => extracting sha256:40748add9f4f6f944f334cbfc286590d6e93f60fb06f6ee7ffa1b894080a  0.3s
 => => extracting sha256:f27677aa9900574e8590bf720b786f8967d88729197d0238afb61856abc1  0.0s
 => => extracting sha256:56ea9ca2dc43dac76e7b3da138ffcba0b60a2bc456f9262be9e1c9bd37aa  0.1s
 => => extracting sha256:95e91f534ac477f7a5ae3f1e6ac6b1a3a1f5b3287127d83f09b2ec456e29  0.0s
 => [internal] load build context                                                      0.0s
 => => transferring context: 91B                                                       0.0s
 => [2/6] WORKDIR /usr/src/devops-project                                              0.1s
 => [3/6] COPY requirements.txt /usr/src/devops-project/                               0.0s
 => ERROR [4/6] RUN pip install --no-cache-dir -r requirements.txt                     0.1s
------
 > [4/6] RUN pip install --no-cache-dir -r requirements.txt:
0.077 exec /bin/sh: exec format error
------
Dockerfile:6
--------------------
   4 |     COPY requirements.txt /usr/src/devops-project/
   5 |
   6 | >>> RUN pip install --no-cache-dir -r requirements.txt
   7 |     RUN useradd -m appuser
   8 |
--------------------
ERROR: failed to build: failed to solve: process "/bin/sh -c pip install --no-cache-dir -r requirements.txt" did not complete successfully: exit code: 255
```

**Notes:** the base layer hashes here (`56ea9ca...`, `40748add...`) differ from the arm64 build in section 6 (`440e104...`, `48fb009...`), so the same tag `python:3.15.2-slim` gave different layers for each platform. Steps 1 to 3 (`FROM`, `WORKDIR`, `COPY`) finished, and the error came at step 4, the first `RUN`.

**What it proves:** the failure line names `/bin/sh`, not `pip` or my packages. `devbox` is arm64 and the image was requested for amd64, so the program could not be started (`exec format error`). The arm64 build of the same Dockerfile works (sections 6 to 10). The Phase 3 plan is to build on `ubuntu-24.04-arm`, so the image stays arm64. Details: incident [#9](../incident-log.md).

## 12. Experiment: forced out-of-memory kill

**Claim:** a container with a 64 MB memory limit that tries to use about 500 MB is killed; the exit code is 137, Docker reports `OOMKilled false`, and only the kernel log shows that it was an out-of-memory kill.

**Command (on `devbox`):**
```
docker run --name hog --memory 64m devops-project python -c "x = 'a' * 500000000"
docker inspect -f '{{.State.ExitCode}}' '{{.State.OOMKilled}}' hog
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' hog
docker inspect --format '{{.HostConfig.Memory}}' hog
sudo dmesg | grep -i -E "oom|killed process"
docker run -d --name sleeper python:3.15.2-slim sleep 300
docker kill sleeper
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' sleeper
sudo dmesg | grep -i -E "oom|killed process"
```

**Output:**
```
ubuntu@devbox:~/devops-project$ docker run --name hog --memory 64m devops-project python -c "x = 'a' * 500000000"
ubuntu@devbox:~/devops-project$ docker inspect -f '{{.State.ExitCode}}' '{{.State.OOMKilled}}' hog
137
error: no such object: {{.State.OOMKilled}}
ubuntu@devbox:~/devops-project$ docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' hog
137 false
ubuntu@devbox:~/devops-project$ docker inspect --format '{{.HostConfig.Memory}}' hog
67108864
ubuntu@devbox:~/devops-project$ sudo dmesg | grep -i -E "oom|killed process"
[62577.788269] python invoked oom-killer: gfp_mask=0xcc0(GFP_KERNEL), order=0, oom_score_adj=0
[62577.788335]  oom_kill_process+0x1f8/0x3e0
[62577.788393] [  pid  ]   uid  tgid total_vm      rss rss_anon rss_file rss_shmem pgtables_bytes swapents oom_score_adj name
[62577.788395] oom-kill:constraint=CONSTRAINT_MEMCG,nodemask=(null),cpuset=docker-807aac88ade8130fdd755228c809033a54bc558b173e590a12e90681ab0d7709.scope,mems_allowed=0,oom_memcg=/system.slice/docker-807aac88ade8130fdd755228c809033a54bc558b173e590a12e90681ab0d7709.scope,task_memcg=/system.slice/docker-807aac88ade8130fdd755228c809033a54bc558b173e590a12e90681ab0d7709.scope,task=python,pid=40462,uid=1000
[62577.788403] Memory cgroup out of memory: Killed process 40462 (python) total-vm:501508kB, anon-rss:65024kB, file-rss:4992kB, shmem-rss:0kB, UID:1000 pgtables:196kB oom_score_adj:0
ubuntu@devbox:~/devops-project$ docker run -d --name sleeper python:3.15.2-slim sleep 300
Unable to find image 'python:3.15.2-slim' locally
3.15.2-slim: Pulling from library/python
Digest: sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e
Status: Downloaded newer image for python:3.15.2-slim
2cda92a189376a76540679cbc5de4079c6ccc41885dfddb34cb6735fe12331e8
ubuntu@devbox:~/devops-project$ docker kill sleeper
sleeper
ubuntu@devbox:~/devops-project$ docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' sleeper
137 false
ubuntu@devbox:~/devops-project$ sudo dmesg | grep -i -E "oom|killed process"
[62577.788269] python invoked oom-killer: gfp_mask=0xcc0(GFP_KERNEL), order=0, oom_score_adj=0
[62577.788335]  oom_kill_process+0x1f8/0x3e0
[62577.788393] [  pid  ]   uid  tgid total_vm      rss rss_anon rss_file rss_shmem pgtables_bytes swapents oom_score_adj name
[62577.788395] oom-kill:constraint=CONSTRAINT_MEMCG,nodemask=(null),cpuset=docker-807aac88ade8130fdd755228c809033a54bc558b173e590a12e90681ab0d7709.scope,mems_allowed=0,oom_memcg=/system.slice/docker-807aac88ade8130fdd755228c809033a54bc558b173e590a12e90681ab0d7709.scope,task_memcg=/system.slice/docker-807aac88ade8130fdd755228c809033a54bc558b173e590a12e90681ab0d7709.scope,task=python,pid=40462,uid=1000
[62577.788403] Memory cgroup out of memory: Killed process 40462 (python) total-vm:501508kB, anon-rss:65024kB, file-rss:4992kB, shmem-rss:0kB, UID:1000 pgtables:196kB oom_score_adj:0
```

**Notes:** the first `docker inspect` failed because `--format` takes one template string; my second quoted string was treated as another container name. Both fields have to be inside the same string. `docker run` printed nothing at all, no message and no traceback. I ran `dmesg` twice: the first time before starting `sleeper`, the second time after `docker kill sleeper`. Both printed the same five lines.

**What it proves:** `HostConfig.Memory` is `67108864` (64 MiB), so the limit was applied. The kernel log has `python invoked oom-killer` and `Memory cgroup out of memory: Killed process 40462 (python)`, with `CONSTRAINT_MEMCG` (a memory cgroup limit), `anon-rss:65024kB` (about 63.5 MiB, close to the 64 MiB limit), `total-vm:501508kB` (virtual size, about 490 MiB) and `uid=1000` (the UID of `appuser`, section 9). The cgroup in that line is `docker-807aac88....scope`; I did not compare that ID with the container ID of `hog`. Docker said `OOMKilled false` even though the kernel log shows an OOM kill, and a plain `docker kill` gives the same `137 false` line, so that line alone does not tell the two causes apart. The kernel log shows one OOM kill and got no new line after `docker kill sleeper`. I do not know why Docker's field stayed `false`. Details: incident [#10](../incident-log.md).
