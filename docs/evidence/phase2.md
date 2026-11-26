# Phase 2 evidence: containerize the Flask app

**Status:** in progress. This file covers the app running locally on my Mac (sections 1-4) and the pytest tests (section 5). The container and the VM run are added as I do them.

**Date started:** 2026-11-06 | **Host:** Mac (Apple Silicon), Python 3.15.2, Flask 3.1.3

**Built from:** sections 1-4: `app/app.py` at commit `fb4f6de` (the file was renamed to `app/main.py` in `36803e9`); section 5: `tests/test_app.py` at commit `328dd9a`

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
