# Windows 11 Laptop Environment & Project Readiness Audit — `ASproject_hybrid`

**Audit Date:** December 16, 2026 (`18:50 IST`)  
**Audited Machine:** Local Windows 11 Pro Host (`64-bit`)  
**Target Project:** `ASproject_hybrid` (`D:\GIT HUB\project\project\ASproject_hybrid`)  
**Audit Mode:** Strictly read-only inspection (no system, PATH, package, Docker, or permission modifications performed).

---

## 1. Executive Summary & Overall Readiness Score

### Overall Readiness Score: **79 / 100 (`WARNING` — Ready with Targeted Environment Fixes)**

**Transparent Scoring Breakdown:**

| Category | Weight | Score | Status | Notes |
|---|---:|---:|---|---|
| Hardware & Virtualization (CPU, RAM, WSL2) | 20 | **13 / 20** | **WARNING** | 12-thread CPU & WSL2 Hyper-V active, but RAM (`1.04 GiB` free / `15.70 GiB`) and Commit (`0.49 GiB` free / `33.84 GiB`) are heavily saturated, causing IDE Java LS OOM crashes. |
| Storage & Permissions (`C:`, `D:`, `E:`, ACLs) | 15 | **12 / 15** | **WARNING** | Repo & `D:` (`51.76 GB` free) are healthy & writable; `C:` (`20.90 GB` / `227.07 GB` free, ~9.2%) is tight given Docker `docker_data.vhdx` (`7,582 MB`) and Windows pagefile. |
| Python Environment & Dependencies | 20 | **15 / 20** | **WARNING** | `python/venv` (`3.12.10`) has `requirements.txt` + core test tools (`181/181` offline tests pass on `3.14.10` too), but root `.venv` lacks `filelock`/`python-dotenv`/`SQLAlchemy`, `3.12` Store venvs fail in restricted shells, and dev tools (`pylint`, `mypy`, `bandit`, `safety`, `isort`) are missing. |
| Java JDK & Maven | 15 | **13 / 15** | **WARNING** | Microsoft OpenJDK `25.0.3+9-LTS` & Apache Maven `3.10.3` are installed and pass `45/45` tests, but `mvn` is **not** on system `PATH` (must invoke `C:\tools\apache-maven\maven-3.10.3\bin\mvn.cmd`). |
| Docker, Compose & IPFS/Kubo | 15 | **13 / 15** | **PASS / WARNING** | Docker Desktop `4.99.0` / Engine `29.9.3` / Compose `v5.7.0` + `ipfs/kubo:v0.27.0` work cleanly; pre-existing `m3val-ipfs-a` holds `127.0.0.1:5001` (Compose conflict) and no host `ipfs.exe` CLI is installed. |
| Network Ports & Local Connectivity | 10 | **8 / 10** | **WARNING** | Ports `80`, `443`, `5000`, `8080`, `9000` are free; `5001` (`m3val-ipfs-a`), `5002` (`m3val-ipfs-b`), `5556` (`m3val-flask-app`), and `9092` (`m4val-java-container`) are occupied by left-over test containers. |
| Git, Editors & Optional Cloud CLI | 5 | **5 / 5** | **PASS** | Git `2.56.0`, GCM `2.9.1`, VS Code `1.151.0` (with Python/Java/Docker extensions), Antigravity IDE `2.10.0` installed. Optional `gh` & `vercel` CLIs absent. |
| **Total** | **100** | **79 / 100** | **WARNING** | Exact weighted sum (`13+12+15+13+13+8+5`). |

---

## 2. System Hardware & Windows 11 Information

| Metric | Observed Value |
|---|---|
| **Windows Edition / Version** | `Microsoft Windows 11 Pro`, `10.0.26300` (Build `26300`), `64-bit` |
| **System Last Boot** | `16-12-2026 14:21:18` (~4h 55m uptime at audit time) |
| **CPU** | `12th Gen Intel(R) Core(TM) i5-1230U` — `10` physical cores, `12` logical processors, `71%` load |
| **Physical RAM** | `16,463,352 KB` (`15.70 GiB`) total; **`1,089,580 KB` (`1.04 GiB`, ~6.6%) free** |
| **Virtual / Commit Memory** | `35,483,500 KB` (`33.84 GiB`) total; **`512,452 KB` (`0.49 GiB`, ~1.4%) free** |
| **GPU** | `Intel(R) Iris(R) Xe Graphics`, Driver `31.0.101.5186` |
| **Disk `C:`** | `NTFS`, `227.07 GB` total, **`20.90 GB` free** (~9.2% free) |
| **Disk `D:`** | `NTFS`, `102.54 GB` total, **`51.76 GB` free** (hosts project) |
| **Disk `E:`** | `NTFS`, `146.48 GB` total, **`97.29 GB` free** |
| **WSL2 Configuration** | Default distro: `kali-linux` (`Stopped`, v2); Docker backend: `docker-desktop` (`Running`, v2) |
| **Virtualization & Hyper-V Services** | `vmcompute`: `Running` (Manual); `WslService`: `Running` (Automatic); `com.docker.service`: `Stopped` (Manual; Docker Desktop uses WSL2 `docker-desktop`). *(Note: `Win32_Processor.VirtualizationFirmwareEnabled` reports `False` because the Windows hypervisor is already booted beneath the OS.)* |

**Top Host Memory Consumers Observed (`WorkingSet64`):** `Memory Compression` (`2605.6 MB`), `Code` (`619.9 MB` + `231.5 MB`), `vmmemWSL` (`555.5 MB`), `firefox` (`398.6` + `266.8` + `207.6 MB`), `msedge` (`336.8 MB`), `Antigravity IDE` (`298.6` + `276.0 MB`), `explorer` (`297.9 MB`), `MsMpEng` (`261.4 MB`).

---

## 3. Development Tools Inventory

| Tool | Installed | Version | Executable Path | In PATH | Functional | Project Compatibility |
|---|---|---|---|---|---|---|
| **Git** | Yes | `2.56.0.windows.4` | `C:\Program Files\Git\cmd\git.exe` | Yes | Yes (`git --version`) | **Compatible** (`PASS`) |
| **Git Credential Manager** | Yes | `2.9.1+6760f0ef...` | Bundled via Git | Yes (`git credential-manager`) | Yes | **Compatible** (`PASS`) |
| **GitHub CLI (`gh`)** | No | — | — | No | No | Optional (`OPTIONAL`) |
| **Visual Studio Code** | Yes | `1.151.0` (`x64`) | `C:\Users\ankur\AppData\Local\Programs\Microsoft VS Code\bin\code.cmd` | Yes | Yes (`code --version`) | **Compatible** (`PASS`) |
| **Python (Global)** | Yes | `3.14.10` | `C:\Program Files\Python314\python.exe` | Yes (1st match) | Yes | **Compatible** with `addopts` override; missing `pytest-cov` (`WARNING`) |
| **Python (Store)** | Yes | `3.12.10` (`3.12.2800.0`) | `C:\Users\ankur\AppData\Local\Microsoft\WindowsApps\python3.12.exe` | App alias | Blocked in AppContainer sandboxes | **Conflict risk** with venv stubs (`WARNING`) |
| **Python Launcher (`py`)** | Yes | `3.14.10150.0` | `C:\WINDOWS\py.exe` | Yes | Yes (`py -0p` lists `3.14 *`, `3.12`) | **Compatible** (`PASS`) |
| **pip** | Yes | `26.3` (`3.14`) / `25.0.1` (`python/venv`) | Module `pip` | Yes | Yes (`pip check` clean) | **Compatible** (`PASS`) |
| **venv** | Yes | Standard library (`3.14` & `3.12`) | `python -m venv` | Yes | Yes | Existing repo venvs use `3.12` Store (`WARNING`) |
| **Node.js** | Yes | `v26.12.1` | `C:\Program Files\nodejs\node.exe` | Yes | Yes | Optional for current backend (`OPTIONAL`) |
| **npm** | Yes | `11.18.0` | `C:\Program Files\nodejs\npm.cmd` | Yes | Yes | Optional (`OPTIONAL`) |
| **Java JDK (Primary)** | Yes | `25.0.3+9-LTS` (Microsoft OpenJDK) | `C:\Program Files\Microsoft\jdk-25.0.3.9-hotspot\bin\java.exe` (+ `javac.exe`) | Yes | Yes (`java`/`javac -version`) | **Compatible** (`pom.xml` requires Java `25`) (`PASS`) |
| **Java JDK (Other)** | Yes | JDK `25.0.3` (Oracle), JDK `24.0.2`, JRE `1.8.0_491` | `C:\Program Files\Java\...` | No (`Microsoft JDK 25` precedes) | Not primary | Multiple installs present (`WARNING`) |
| **Apache Maven** | Yes | `3.10.3` | `C:\tools\apache-maven\maven-3.10.3\bin\mvn.cmd` | **No** | Yes when invoked by full path | **Requires PATH update** or full path (`WARNING`) |
| **Docker Desktop** | Yes | `4.99.0` (`245822`) | `C:\Program Files\Docker\Docker` | Yes | Yes (`desktop-linux` WSL2) | **Compatible** (`PASS`) |
| **Docker Engine** | Yes | `29.9.3` (API `1.56`) | Engine inside WSL2 `docker-desktop` | Yes | Yes (`overlayfs`, `linux/amd64`) | **Compatible** (`PASS`) |
| **Docker Compose** | Yes | `v5.7.0` | Docker CLI plugin | Yes | Yes (`docker compose version`) | **Compatible** (`PASS`) |
| **PowerShell** | Yes | `5.1.26100.10248` (`pwsh` absent) | `C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe` | Yes | Yes | **Compatible** (`PASS`) |
| **Kubo / IPFS CLI** | **No** | — | (`C:\kubo` lacks `ipfs.exe`) | `C:\kubo` on PATH | `Get-Command ipfs` = `NOT_FOUND` | Handled via Docker `ipfs/kubo:v0.27.0` (`WARNING`) |
| **Vercel CLI** | **No** | — | — | No | — | Optional (`OPTIONAL`) |

---

## 4. Python Environment Audit

### Installed Interpreters & Virtual Environments
1. **`C:\Program Files\Python314\python.exe` (`3.14.10`, default `python` & `py *`):**
   - `python -m pip check`: `No broken requirements found.`
   - Runtime packages present: `Flask 3.1.3`, `Werkzeug 3.1.8`, `SQLAlchemy 2.0.51`, `Flask-SQLAlchemy 3.1.1`, `requests 2.34.2`, `python-dotenv 1.2.2`, `filelock 3.29.5`, `Jinja2 3.1.6`, `itsdangerous 2.2.0`, `pytest 9.1.1`, `flake8 7.3.0`, `black 26.5.1`.
   - **Missing in global `3.14.10`:** `gunicorn` (POSIX-only, does not run on Windows), `pytest-cov` (causes bare `pytest` using `pyproject.toml` `--cov` `addopts` to fail without `-o addopts=""`), `pytest-mock`, `pytest-flask`, `pylint`, `mypy`, `isort`, `bandit`, `safety`. Also `pytest.exe` / `langsmith` `xxhash` triggers Windows App Control blocks without `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`.
2. **`python/venv/` (`64.86 MB`, Python `3.12.10` Windows Store base):**
   - `pip check`: `No broken requirements found.`
   - Matches `python/requirements.txt` (`Flask 3.0.2`, `Flask-SQLAlchemy 3.1.1`, `SQLAlchemy 2.0.23`, `requests 2.31.0`, `gunicorn 21.2.0`, `Werkzeug 3.0.1`, `itsdangerous 2.1.2`, `Jinja2 3.1.3`, `python-dotenv 1.0.0`, `filelock 3.13.1`) plus `pytest 7.4.4`, `pytest-cov 4.1.0`, `pytest-flask 1.3.0`, `pytest-mock 3.12.0`, `flake8 6.1.0`, `black 23.12.0`.
   - **Missing from `requirements-dev.txt`:** `pylint`, `mypy`, `bandit`, `safety`, `isort`, `ipython`.
   - **Limitation:** Fails inside AppContainer/sandboxed processes because its `pyvenv.cfg` targets Microsoft Store `WindowsApps\...\python.exe`; works in unsandboxed user shells.
3. **Root `.venv/` (`19.85 MB`, Python `3.12.10` Store base):**
   - Incomplete: contains `Flask 3.0.2`, `requests 2.31.0`, `Werkzeug 3.0.1`, `gunicorn 21.2.0`, etc., **but lacks `python-dotenv`, `filelock`, `SQLAlchemy`, `Flask-SQLAlchemy`, and `pytest`** — cannot even import `blocksharecloud.config` (`ModuleNotFoundError: No module named 'dotenv'`).
4. **Root `venv/` (`35.04 MB`, Python `3.12.10` Store base):** Legacy third virtual environment in repo root; redundant alongside `python/venv` and `.venv`.

---

## 5. Java & Maven Audit

- **Required (`java/pom.xml`):** Java `25` (`maven.compiler.source/target/release = 25`), `jackson-databind 2.18.2`, `junit 4.13.2`, `mockito-core 5.2.0`, `maven-shade-plugin 3.6.1`.
- **Installed JDK:** Microsoft OpenJDK `25.0.3+9-LTS` at `C:\Program Files\Microsoft\jdk-25.0.3.9-hotspot`. Machine `JAVA_HOME` points directly to this path.
- **Installed Maven:** Apache Maven `3.10.3` at `C:\tools\apache-maven\maven-3.10.3\bin\mvn.cmd`.
- **PATH Gap (`WARNING`):** `mvn` is **not** in User or Machine `PATH` (`Get-Command mvn` = `NOT_FOUND`). Calling `& "C:\tools\apache-maven\maven-3.10.3\bin\mvn.cmd" clean test package` succeeded completely (`45/45` JUnit tests passed, built `java-microservice-1.0.0-uber.jar` in `16.5s`).

---

## 6. Docker & IPFS Environment Audit

- **Docker Engine:** Running cleanly via Docker Desktop `4.99.0` (`WSL2` backend, Linux `x86_64`, `overlayfs`, `7.61 GiB` VM RAM allocated, `12` CPUs).
- **Docker Disk Usage (`docker system df`):** `8` images (`1.261 GB`), `9` containers (`532.5 kB`), `2` volumes (`114.2 kB`), `48` build cache layers (`1.76 GB`). WSL virtual disks: `docker_data.vhdx` (`7,582 MB`), `ext4.vhdx` (`96 MB`).
- **Existing Containers (Preserved Untouched):**
  - `m3val-ipfs-a` (`ipfs/kubo:v0.27.0`, Up & healthy, `127.0.0.1:5001->5001`, `127.0.0.1:4001->4001`, volume `m3val-ipfs-a-data`)
  - `m3val-ipfs-b` (`ipfs/kubo:v0.27.0`, Up & healthy, `127.0.0.1:5002->5001`, `127.0.0.1:4002->4001`, volume `m3val-ipfs-b-data`)
  - `m3val-flask-app` (`asproject_hybrid-flask-app`, Up & healthy, `127.0.0.1:5556->5000`)
  - `m4val-java-container` (`m4val-java-microservice`, Up & healthy, `127.0.0.1:9092->9000`)
  - Plus 2 `ghcr.io/github/github-mcp-server` containers (`dazzling_faraday`, `objective_northcutt`) and 3 exited `hello-world` containers.
- **Dockerfile Build Capability:** Confirmed (`docker compose build` built both `asproject_hybrid-flask-app:latest` and `asproject_hybrid-java-service:latest` cleanly, and `nginx:alpine` image is pulled).
- **IPFS Status:** No native `ipfs.exe` binary on Windows (`C:\kubo` contains docs/install script only), so local IPFS requires Docker Kubo (`ipfs/kubo:v0.27.0`, already running and responsive at `http://127.0.0.1:5001`).

---

## 7. Network & Port Audit

| Port | Expected Service | Current Listener / Status | PID / Process | Explains Crash? |
|---|---|---|---|---|
| `80` | Nginx HTTP (`docker-compose.yml`) | **Free** | — | No |
| `443` | Nginx HTTPS (optional TLS) | **Free** | — | No |
| `3000` | CORS dev frontend example | **Free** | — | No |
| `4001` | Kubo Swarm (`m3val-ipfs-a`) | **In Use** (`127.0.0.1:4001`) | `43488` (`com.docker.backend`) | No (Compose `ipfs` does not publish `4001`) |
| `4002` | Kubo Swarm B (`m3val-ipfs-b`) | **In Use** (`127.0.0.1:4002`) | `43488` (`com.docker.backend`) | No |
| `5000` | Flask API (`flask` / `docker-compose.yml`) | **Free** | — | Confirms default local Flask is stopped |
| `5001` | Kubo RPC API (`docker-compose.yml` & `.env.example`) | **CONFLICT** (`127.0.0.1:5001`) | `43488` (`com.docker.backend` -> `m3val-ipfs-a`) | Blocks `docker compose up` `ipfs` service only (usable directly for local Flask dev!) |
| `5002` | Kubo B RPC API (`m3val-ipfs-b`) | **In Use** (`127.0.0.1:5002`) | `43488` (`com.docker.backend`) | No |
| `5556` | `m3val-flask-app` test container | **In Use** (`127.0.0.1:5556`) | `43488` (`com.docker.backend`) | No |
| `8080` | Kubo Gateway (`docker-compose.yml`) | **Free** | — | No |
| `9000` | Java Microservice (`Main.java` / Compose) | **Free** | — | Confirms default local Java is stopped |
| `9092` | `m4val-java-container` test container | **In Use** (`127.0.0.1:9092`) | `43488` (`com.docker.backend`) | No |

- **Loopback / Localhost:** `127.0.0.1` ICMP/TCP healthy (`True`).

---

## 8. Storage & Permissions Audit

- **Free Disk Space:** `C:\` **`20.90 GB`** free (`227.07 GB` total); `D:\` **`51.76 GB`** free (`102.54 GB` total); `E:\` **`97.29 GB`** free (`146.48 GB` total).
- **Project Footprint (`D:\GIT HUB\project\project\ASproject_hybrid`):** `136,196,499` bytes (`129.89 MB`), dominated by 3 redundant venvs (`python/venv` `64.86 MB`, `venv` `35.04 MB`, `.venv` `19.85 MB` = `119.75 MB`).
- **Write Directories & ACLs:**
  - Repo root ACL grants `BUILTIN\Administrators` / `NT AUTHORITY\SYSTEM` (`FullControl`) and `NT AUTHORITY\Authenticated Users` (`Modify, Synchronize`).
  - `python/uploads`, `python/downloads`, `logs`, `python/logs` exist and are writable (`Directory` attribute, not read-only). `data/` does not exist on host yet (`docker-compose.yml` creates/mounts it at runtime).
  - `TEMP`: `C:\Users\ankur\AppData\Local\Temp` (writable).

---

## 9. Editor & Development Tools Audit

| Tool / Extension Set | Installed | Category | Verified Evidence |
|---|---|---|---|
| **Visual Studio Code** (`1.151.0`) | Yes | Essential / Primary | Python (`ms-python.python`, `vscode-pylance`, `debugpy`), Java (`redhat.java@1.55.0`, `vscjava.vscode-java-pack`, `vscode-maven`, `vscode-java-test`, `vscode-java-debug`), Docker (`ms-azuretools.vscode-docker`, `vscode-containers`), YAML (`redhat.vscode-yaml`), GitLens, GitHub Actions, DotENV, Snyk (`snyk-vulnerability-scanner`) all verified via `code --list-extensions`. |
| **Antigravity IDE** (`2.10.0`) | Yes | Active IDE | Verified in Uninstall registry & PATH. |
| **IntelliJ IDEA / PyCharm** | **No** | Optional | Not installed (`C:\Program Files\JetBrains` absent). |
| **Postman** (`12.40.4`) | Yes | Optional | Verified at `C:\Users\ankur\AppData\Local\Postman`. |
| **MongoDB + Compass + mongosh** | Yes | Optional (Not needed by project) | Installed (`8.3.4` / `1.53.4` / `2.9.2`), unused by `ASproject_hybrid`. |

*(Note: `redhat.java@1.55.0` is configured with `-Xmx2G`, which caused the 3 `hs_err_pid*.log` native OOM crashes under heavy RAM/WSL2 pressure.)*

---

## 10. Project-to-Laptop Compatibility Matrix

| Project Requirement | Required Version / Config | Laptop Status | Compatible? | Action Needed |
|---|---|---|---|---|
| **Windows OS** | Windows 10/11 64-bit + WSL2 | Windows 11 Pro `10.0.26300` x64 + WSL2 running | **Yes** | None |
| **RAM / Virtual Memory** | >= 16 GB RAM with headroom for Docker + IDE | `15.70 GiB` RAM (**`1.04 GiB` free**), **`0.49 GiB` free commit** | **Warning** | Close unused browsers/containers or cap WSL2 RAM (`%USERPROFILE%\.wslconfig`) & Java LS `-Xmx` |
| **Disk Space** | >= 10 GB free on project drive; >= 20–30 GB on `C:` for Docker/pagefile | `D:` `51.76 GB` free; **`C:` `20.90 GB` free** | **Warning** | Keep `C:` above `25–30 GB` free (or move Docker disk / prune unused cache when authorized) |
| **Python Runtime** | `3.11+` (`requirements.txt`) | `3.14.10` (PATH) & `3.12.10` (Store) | **Yes** | Standardize on one `.venv` built from `Python 3.14.10` or `3.11` |
| **Python Dependencies** | `python/requirements.txt` + `requirements-dev.txt` | Complete in `python/venv`; partial in `3.14.10` & root `.venv` | **Partial** | Recreate `.venv` from `Python 3.14.10` & install `requirements.txt` + `requirements-dev.txt` |
| **Java JDK** | JDK `25` (`java/pom.xml`) | Microsoft OpenJDK `25.0.3+9-LTS`, `JAVA_HOME` set | **Yes** | None |
| **Apache Maven** | Maven `3.9+` (`3.10.3`) | `3.10.3` installed at `C:\tools\apache-maven\maven-3.10.3` | **Warning** | Add `C:\tools\apache-maven\maven-3.10.3\bin` to User `PATH` |
| **Git** | Git CLI | `2.56.0.windows.4` + GCM `2.9.1` on PATH | **Yes** | None |
| **Docker & Compose** | Docker Engine + Compose v2+ | Engine `29.9.3` + Compose `v5.7.0` running | **Yes** | None |
| **IPFS / Kubo** | Kubo `v0.27.0` (`:5001` API) | Docker `ipfs/kubo:v0.27.0` running (`m3val-ipfs-a/b`); no `ipfs.exe` | **Yes** (Docker) | Stop `m3val-ipfs-a` before running `docker compose up` on `:5001` |
| **Network Ports** | `80`, `5000`, `5001`, `8080`, `9000` free for full Compose | `80`, `5000`, `8080`, `9000` free; **`5001` held by `m3val-ipfs-a`** | **Warning** | Stop `m3val-*` when ready to run `docker compose up` |
| **Environment Vars** | Root `.env` from `.env.example` | Root `.env` absent (`.env.example` present) | **Warning** | Run `Copy-Item .env.example .env` before `flask run` / `docker compose up` |

---

## 11. Compatibility & Risk Classification

| Finding | Classification | Severity |
|---|---|---|
| Host physical RAM (`1.04 GiB` free) & commit (`0.49 GiB` free) saturation causing IDE JVM OOMs | **WARNING** | **HIGH** |
| Port `5001` occupied by `m3val-ipfs-a` blocking `docker compose up` `ipfs` service | **WARNING** | **MEDIUM** |
| Apache Maven `3.10.3` missing from system/user `PATH` | **WARNING** | **MEDIUM** |
| Root `.venv` missing `python-dotenv`/`filelock`/`SQLAlchemy`, and repo venvs bound to Windows Store Python `3.12` stubs blocked inside restricted sandboxes | **WARNING** | **MEDIUM** |
| Global Python `3.14.10` missing `pytest-cov`/`pytest-mock`/`pytest-flask`/`pylint`/`mypy`/`bandit`/`safety` (requires `-o addopts=""` & `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` for `pytest`) | **WARNING** | **MEDIUM** |
| Missing root `.env` file (`flask run` without `FLASK_SKIP_DOTENV=1` can walk up into parent dirs) | **WARNING** | **MEDIUM** |
| `C:` drive free space (`20.90 GB` / `9.2%`) tight alongside WSL2 `docker_data.vhdx` (`7.58 GB`) & Windows pagefile | **WARNING** | **MEDIUM** |
| Native Windows `ipfs.exe` absent (`C:\kubo` only has docs/script; Docker Kubo works fine) | **WARNING** | **LOW** |
| `gunicorn` incompatible with native Windows (POSIX `fcntl`; works in Docker Linux container) | **PASS (in Docker)** | **LOW** |
| Optional tools (`gh`, `vercel`, `pwsh`, IntelliJ IDEA, PyCharm) absent | **OPTIONAL** | **LOW** |

---

## 12. Safe Ordered Remediation Plan (No Automatic Changes Applied)

### A. Required Before Running Locally
1. **Create `.env` from `.env.example`:**
   - **Why:** Prevents `flask.cli` parent-directory `.env` lookup errors and supplies app configuration.
   - **Command (Standard PowerShell, no Admin):**
     ```powershell
     cd "D:\GIT HUB\project\project\ASproject_hybrid"
     Copy-Item .env.example .env
     ```
   - **Verify:** `Test-Path .env` returns `True`.
2. **Recreate one clean project `.venv` using Python `3.14.10` (after optional cleanup of broken Store `.venv`):**
   - **Why:** Root `.venv` lacks `python-dotenv`/`filelock`/`SQLAlchemy`, and Store `3.12` venvs fail under sandboxed security policies.
   - **Download/Docs:** https://www.python.org/downloads/ (Python `3.14.10` already installed).
   - **Command (Standard PowerShell, no Admin):**
     ```powershell
     py -3.14 -m venv .venv
     .\.venv\Scripts\Activate.ps1
     python -m pip install --upgrade pip setuptools wheel
     pip install -r python\requirements.txt -r python\requirements-dev.txt
     ```
     *(If installing `gunicorn` on Windows fails or stays unused natively, install everything except `gunicorn` or install via `requirements-dev.txt` — Flask/Waitress/Docker handle serving.)*
   - **Verify:** `.\.venv\Scripts\python.exe -m pytest python\tests -v` runs without `-o addopts=""`.
3. **Free system RAM & set a WSL2 memory ceiling (`%USERPROFILE%\.wslconfig`):**
   - **Why:** Prevents native `malloc` OOM crashes (`hs_err_pid*.log`) when Docker Desktop + VS Code + Antigravity + browsers run together on 16 GB RAM.
   - **Docs:** https://learn.microsoft.com/en-us/windows/wsl/wsl-config
   - **Action (No Admin, restart Docker Desktop afterward):** Create `C:\Users\ankur\.wslconfig` limiting WSL2 RAM (e.g. `memory=4GB`, `swap=4GB`) and optionally lower VS Code `java.jdt.ls.vmargs` `-Xmx1G` in VS Code user settings.
   - **Verify:** Check available commit memory via `Get-CimInstance Win32_OperatingSystem` (`FreeVirtualMemory` > several GB) and zero new `hs_err_pid*.log` files.

### B. Required for Java Development
1. **Add Apache Maven `3.10.3` to User `PATH`:**
   - **What:** `C:\tools\apache-maven\maven-3.10.3\bin` is missing from `PATH`.
   - **Docs:** https://maven.apache.org/install.html
   - **Command (User `PATH`, no Admin; open a new terminal afterward):**
     ```powershell
     [Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path","User") + ";C:\tools\apache-maven\maven-3.10.3\bin", "User")
     ```
   - **Verify:** In a new terminal, `mvn -version` prints `Apache Maven 3.10.3`.

### C. Required for Full `docker compose up` Deployment
1. **Clear pre-existing manual validation containers holding ports `5001` / `5002` / `5556` / `9092` (only when you are ready):**
   - **What:** `m3val-ipfs-a` holds `127.0.0.1:5001`, blocking Compose `ipfs`.
   - **Docs:** https://docs.docker.com/compose/
   - **Command (No Admin, only if those temporary `m3val-*`/`m4val-*` containers are no longer needed):**
     ```powershell
     docker stop m3val-ipfs-a m3val-ipfs-b m3val-flask-app m4val-java-container
     ```
   - **Verify:** `docker compose up -d` and `docker compose ps` show `blocksharecloud-ipfs`, `blocksharecloud-java`, `blocksharecloud-api`, and `blocksharecloud-nginx` all `Up` / `healthy`.
2. **Reclaim `C:` disk space (`20.90 GB` free):**
   - **Why:** Prevents Windows pagefile + Docker VHDX exhaustion.
   - **Command (Optional safe Docker cleanup when ready):** `docker builder prune` or move Docker Desktop disk image location in Docker Desktop Settings (`Resources -> Advanced -> Disk image location`) to `E:\` (`97.29 GB` free).

### D. Required for Vercel Deployment
1. **Install Vercel CLI (if deploying from this laptop):**
   - **Docs:** https://vercel.com/docs/cli
   - **Command (No Admin):** `npm install -g vercel`
   - **External requirement:** Provision an externally reachable Kubo-RPC-compatible IPFS endpoint (`IPFS_HOST` + auth vars) before running `vercel --prod`.
   - **Verify:** `vercel --version`.

### E. Optional Development Tools
- **GitHub CLI (`gh`):** `winget install --id GitHub.cli` (https://cli.github.com/)
- **PowerShell 7 (`pwsh`):** `winget install --id Microsoft.PowerShell` (https://learn.microsoft.com/en-us/powershell/)
- **Native Windows Kubo (`ipfs.exe`):** https://dist.ipfs.tech/#kubo (only needed if you prefer running `ipfs daemon` directly on Windows instead of Docker's `ipfs/kubo:v0.27.0`).

---

## 13. Verification Commands Reference

```powershell
# System memory & disks
Get-CimInstance Win32_OperatingSystem | Select-Object FreePhysicalMemory, FreeVirtualMemory
Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | Select-Object DeviceID, @{N='FreeGB';E={[math]::Round($_.FreeSpace/1GB,2)}}

# Tools & PATH
git --version; python --version; java -version; mvn -version; docker compose version

# Ports & Docker
Get-NetTCPConnection -State Listen | Where-Object LocalPort -in 80,443,5000,5001,8080,9000
docker ps -a
```

---

## 14. Final Environment Verdict (10 Mandatory Questions)

1. **Does this laptop have everything needed to run the Python backend?** **Yes** — Python `3.14.10` and `python/venv` (`3.12.10`) have all runtime packages (only a root `.env` / `FLASK_SKIP_DOTENV=1` is needed to run Flask locally; `gunicorn` requires Docker/Linux).
2. **Does it have everything needed to run the Java microservice?** **Yes** — Microsoft OpenJDK `25.0.3+9-LTS` and the built `java-microservice-1.0.0-uber.jar` run cleanly.
3. **Can it run the complete Docker Compose stack?** **Yes (with one port prerequisite)** — Docker Desktop `4.99.0` / Engine `29.9.3` / Compose `v5.7.0` build and run Linux containers on WSL2, but pre-existing `m3val-ipfs-a` currently occupies port `5001` and must be stopped first.
4. **Can it run local IPFS/Kubo?** **Yes via Docker (`ipfs/kubo:v0.27.0` is already running and healthy on `:5001`/`:5002`)**, though no standalone `ipfs.exe` CLI binary is installed in `C:\kubo`.
5. **Can it execute the complete Python test suite?** **Yes** — `181/181` offline tests pass on Python `3.14.10` (with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` and `-o addopts=""`), and `python/venv` (`3.12.10`) has `pytest` + `pytest-cov` for normal unsandboxed local terminals (`pylint`/`mypy`/`bandit`/`safety` are not installed in either environment).
6. **Can it compile and test the Java application?** **Yes** — Microsoft OpenJDK `25.0.3` and Apache Maven `3.10.3` pass all `45/45` JUnit tests and build the uber JAR cleanly when `mvn.cmd` is invoked by full path (or added to `PATH`).
7. **Does it have enough disk space and memory for development?** **Disk on `D:`/`E:` is sufficient (`51.76 GB` / `97.29 GB` free), `C:` is tight (`20.90 GB` free), and RAM/commit memory is severely strained (`1.04 GiB` physical / `0.49 GiB` virtual free)** — which directly caused the IDE's Java Language Server OOM crashes.
8. **Are there port conflicts?** **Yes for `5001` (and `4001`, `4002`, `5002`, `5556`, `9092`)**, held by left-over `m3val-*` / `m4val-*` validation containers. Ports `5000`, `9000`, `8080`, `80`, `443` are free.
9. **Are there version conflicts?** **Yes (minor):** Multiple Python installs (`3.14.10` default vs `3.12.10` Windows Store powering existing venvs with partial/mismatched dependency sets) and multiple JDKs (`Microsoft OpenJDK 25`, Oracle `25`, `24`, JRE `8`, though `JAVA_HOME` cleanly points to Microsoft OpenJDK `25.0.3`).
10. **What exactly needs to be installed or fixed?**
    - **No major missing runtime**, except **adding `C:\tools\apache-maven\maven-3.10.3\bin` to `PATH`**, **creating root `.env` from `.env.example`**, **recreating one clean `.venv` from `Python 3.14.10` with dev test tools**, **capping WSL2 / VS Code Java LS memory (and closing unused heavy processes)** so host RAM doesn't exhaust, and **stopping `m3val-ipfs-a` before running `docker compose up`** (plus optionally installing `vercel` / `gh` / `ipfs.exe` only if needed).
