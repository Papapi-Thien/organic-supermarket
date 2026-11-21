"""Kiểm thử hộp đen ranh giới bảo mật Frontend, Node ESM client, Vite build và Ops/CI-CD."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = REPO_ROOT / "frontend"

REQUIRED_TEST_IDS: tuple[str, ...] = (
    "welcome-screen",
    "app-title",
    "api-base-url",
    "health-status-badge",
    "health-status-message",
    "health-retry-button",
    "curriculum-empty-state",
)

EXPECTED_DEPLOY_DEFAULT_VARS: tuple[str, ...] = (
    "VPS_APP_DIR",
    "BACKEND_DIR",
    "BACKEND_SERVICE_NAME",
    "READINESS_URL",
    "READINESS_INITIAL_DELAY_SECONDS",
    "READINESS_MAX_ATTEMPTS",
    "READINESS_PERIOD_SECONDS",
    "READINESS_TIMEOUT_SECONDS",
)

EXPECTED_WORKFLOW_PATHS: set[str] = {
    "backend/**",
    "!backend/tests/**",
    "!backend/requirements-dev.txt",
    "!backend/.env.example",
    "deploy/vps/**",
    ".github/workflows/deploy-backend-vps.yml",
}


def _find_valid_git_bash() -> str | None:
    """Tìm Git Bash/POSIX bash hợp lệ, loại bỏ hoàn toàn WSL bash stub trên Windows."""
    blocked_fragments = (
        "system32\\bash.exe",
        "sysnative\\bash.exe",
        "windowsapps\\bash.exe",
    )
    candidates: list[Path] = []
    if os.name == "nt":
        git_bin = shutil.which("git.exe") or shutil.which("git")
        if git_bin:
            git_root = Path(git_bin).resolve().parents[1]
            candidates.append(git_root / "bin" / "bash.exe")
            candidates.append(git_root / "usr" / "bin" / "bash.exe")
        for env_key in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)", "LocalAppData"):
            base_dir = os.environ.get(env_key)
            if base_dir:
                candidates.append(Path(base_dir) / "Git" / "bin" / "bash.exe")
                candidates.append(Path(base_dir) / "Programs" / "Git" / "bin" / "bash.exe")

    for path_entry in os.environ.get("PATH", "").split(os.pathsep):
        if not path_entry:
            continue
        found = shutil.which("bash", path=path_entry)
        if found:
            candidates.append(Path(found))

    for candidate in candidates:
        normalized = str(candidate).replace("/", "\\").lower()
        if any(fragment in normalized for fragment in blocked_fragments):
            continue
        if candidate.is_file():
            return str(candidate)
    return None


def _strip_shell_comments(script_text: str) -> str:
    return "\n".join(
        line
        for line in script_text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    )


def test_tier1_boundary_frontend_security() -> None:
    """Xác nhận frontend không dùng Supabase SDK, không 404/_redirects, không v-html hay secret."""
    pkg_text = (FRONTEND_DIR / "package.json").read_text(encoding="utf-8")
    lock_text = (FRONTEND_DIR / "package-lock.json").read_text(encoding="utf-8")
    assert "@supabase/supabase-js" not in pkg_text
    assert "@supabase/supabase-js" not in lock_text

    for path in FRONTEND_DIR.rglob("*"):
        rel_parts = path.relative_to(FRONTEND_DIR).parts
        if "node_modules" in rel_parts:
            continue
        if path.is_file():
            assert path.name not in {"404.html", "_redirects"}, (
                f"Không được tạo {path.name} gây xung đột SPA fallback "
                f"trên Cloudflare Pages: {path}"
            )

    src_files = [p for p in (FRONTEND_DIR / "src").rglob("*") if p.is_file()]
    assert src_files, "Thư mục frontend/src không được rỗng"

    forbidden_src_tokens = (
        "@supabase/supabase-js",
        "supabase.co",
        "v-html",
        "localhost:8000",
        "127.0.0.1:8000",
        "DATABASE_URL",
        "JWT_SECRET",
        "EMAIL_API_KEY",
        "AI_API_KEY",
        "postgresql://",
        "postgresql+psycopg://",
        "sk-or-v1-",
    )
    for src_file in src_files:
        content = src_file.read_text(encoding="utf-8")
        for token in forbidden_src_tokens:
            assert token not in content, (
                f"Phát hiện chuỗi bị cấm {token!r} bên trong {src_file.relative_to(REPO_ROOT)}"
            )

    index_html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
    assert "v-html" not in index_html


def test_vue_spa_client_and_vite_build_and_selectors() -> None:
    """Kiểm tra Vite 7, đủ 7 data-testid, thực thi client.js trên Node ESM và npm run build."""
    pkg = json.loads((FRONTEND_DIR / "package.json").read_text(encoding="utf-8"))
    assert pkg.get("type") == "module"
    dev_deps = pkg.get("devDependencies", {})
    assert dev_deps.get("vite") == "^7.3.1"
    assert dev_deps.get("@vitejs/plugin-vue") == "^6.0.11"
    assert dev_deps.get("tailwindcss") == "^3.4.19"
    assert bool(pkg.get("engines", {}).get("node")), "package.json thiếu khai báo engines.node"

    for cfg_name in ("vite.config.js", "tailwind.config.js", "postcss.config.js"):
        cfg_text = (FRONTEND_DIR / cfg_name).read_text(encoding="utf-8")
        assert "export default" in cfg_text, f"{cfg_name} phải dùng ESM export default"
        assert "module.exports" not in cfg_text, f"{cfg_name} không được dùng CommonJS"

    vite_cfg = (FRONTEND_DIR / "vite.config.js").read_text(encoding="utf-8")
    assert re.search(r"strictPort\s*:\s*true", vite_cfg), "vite.config.js thiếu strictPort: true"
    assert re.search(r"port\s*:\s*5173\b", vite_cfg), "vite.config.js phải ghim cổng 5173"
    assert re.search(r'host\s*:\s*["\']localhost["\']', vite_cfg), (
        'vite.config.js phải đặt host: "localhost"'
    )

    home_vue = (FRONTEND_DIR / "src" / "views" / "HomeView.vue").read_text(encoding="utf-8")
    badge_vue = (FRONTEND_DIR / "src" / "components" / "StatusBadge.vue").read_text(
        encoding="utf-8"
    )
    client_js = (FRONTEND_DIR / "src" / "api" / "client.js").read_text(encoding="utf-8")
    router_js = (FRONTEND_DIR / "src" / "router" / "index.js").read_text(encoding="utf-8")

    combined_ui = f"{home_vue}\n{badge_vue}"
    for test_id in REQUIRED_TEST_IDS:
        assert f'data-testid="{test_id}"' in combined_ui, (
            f"Thiếu selector khóa cứng data-testid=\"{test_id}\""
        )

    assert 'data-testid="health-status-badge"' in badge_vue
    assert re.search(r':data-status=["\'](?:props\.)?status["\']', badge_vue)
    assert re.search(r'@click=["\']checkHealth(?:\(\))?["\']', home_vue)
    assert re.search(r':data-ui-state=["\'](?:state\.)?uiState["\']', home_vue)
    assert "curriculum-empty-state" in home_vue

    for ux_name, ux_content in (
        ("HomeView.vue", home_vue),
        ("StatusBadge.vue", badge_vue),
        ("client.js", client_js),
    ):
        assert "\u2014" not in ux_content, f"{ux_name} không được chứa dấu gạch ngang dài"

    assert not re.search(r'from\s+["\']vue["\']', client_js), (
        "client.js phải là module JS thuần không import 'vue'"
    )
    assert "createWebHistory" in router_js
    assert "setUnauthorizedHandler" in router_js
    index_html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
    assert '<link rel="icon"' in index_html, 'frontend/index.html phải khai báo <link rel="icon"'

    node_bin = shutil.which("node.exe") or shutil.which("node")
    assert node_bin is not None, "Không tìm thấy trình thực thi Node.js trên máy"

    node_esm_probe = """
import assert from "node:assert/strict";

const client = await import(process.env.CLIENT_MODULE_URL);

assert.strictEqual(client.AUTH_EXPIRED_REDIRECT_PATH, "/login");
delete globalThis.__VITE_API_BASE_URL_TEST__;
assert.strictEqual(client.getApiBaseUrl(), "");

await assert.rejects(
  () => client.apiRequest("/api/v1/health/live"),
  (err) => err instanceof Error && err.message.includes("VITE_API_BASE_URL")
);

globalThis.__VITE_API_BASE_URL_TEST__ = "http://api.contract.local///";
assert.strictEqual(client.getApiBaseUrl(), "http://api.contract.local");

client.setAuthToken("token-abc-123");
assert.strictEqual(client.getAuthToken(), "token-abc-123");

let capturedUrl = "";
let capturedAuth = "";
globalThis.fetch = async (url, init = {}) => {
  capturedUrl = String(url);
  const headers = new Headers(init.headers || {});
  capturedAuth = headers.get("Authorization") || "";
  return new Response(
    JSON.stringify({
      success: true,
      data: {
        status: "healthy",
        service: "organic-store-backend",
        environment: "development"
      }
    }),
    { status: 200, headers: { "Content-Type": "application/json" } }
  );
};

const livePayload = await client.fetchHealthLive();
assert.strictEqual(capturedUrl, "http://api.contract.local/api/v1/health/live");
assert.strictEqual(capturedAuth, "Bearer token-abc-123");
assert.strictEqual(livePayload.data.status, "healthy");

let unauthorizedNotice = null;
client.setUnauthorizedHandler((info) => {
  unauthorizedNotice = info;
});
client.setAuthToken("expired-session-token");
globalThis.fetch = async () =>
  new Response(
    JSON.stringify({ detail: "Phiên đăng nhập đã hết hạn." }),
    { status: 401, headers: { "Content-Type": "application/json" } }
  );

await assert.rejects(
  () => client.apiRequest("/api/v1/protected"),
  (err) => {
    assert.strictEqual(err.status, 401);
    assert.strictEqual(err.redirectTo, "/login");
    return true;
  }
);
assert.ok(!client.getAuthToken());
assert.ok(unauthorizedNotice && unauthorizedNotice.redirectTo === "/login");

globalThis.fetch = async () =>
  new Response(
    JSON.stringify({ detail: "Forbidden" }),
    { status: 403, headers: { "Content-Type": "application/json" } }
  );

await assert.rejects(
  () => client.apiRequest("/api/v1/admin"),
  (err) =>
    err.status === 403 &&
    err.message.includes("Bạn không có quyền thực hiện thao tác này")
);

globalThis.fetch = async () =>
  new Response(
    JSON.stringify({ detail: "Số lượng nhập phải lớn hơn 0." }),
    { status: 422, headers: { "Content-Type": "application/json" } }
  );
await assert.rejects(
  () => client.apiRequest("/api/v1/validate"),
  (err) => err.status === 422 && err.message.includes("Số lượng nhập phải lớn hơn 0.")
);

globalThis.fetch = async () =>
  new Response(
    JSON.stringify({ message: "Yêu cầu không hợp lệ." }),
    { status: 400, headers: { "Content-Type": "application/json" } }
  );
await assert.rejects(
  () => client.apiRequest("/api/v1/bad-request"),
  (err) => err.status === 400 && err.message.includes("Yêu cầu không hợp lệ.")
);

globalThis.fetch = async () => new Response("Upstream 500", { status: 500 });
await assert.rejects(
  () => client.apiRequest("/api/v1/server-error"),
  (err) => err.status === 500 && err.message.length > 0 && !err.message.includes("\\u2014")
);

globalThis.fetch = async () => {
  throw new TypeError("Failed to fetch");
};
await assert.rejects(
  () => client.apiRequest("/api/v1/network-down"),
  (err) => err instanceof Error && err.message.length > 0 && !err.message.includes("\\u2014")
);

const history = [];
let probeShouldFail = true;
const controller = client.createHealthController(
  async () => {
    if (probeShouldFail) {
      throw new Error("Không kết nối được máy chủ");
    }
    return { success: true, data: { status: "healthy" } };
  },
  (snapshot) => {
    history.push({ ...snapshot });
  }
);

const firstSnap = await controller.checkHealth();
assert.strictEqual(history[0].status, "loading");
assert.strictEqual(history[0].uiState, "loading");
assert.strictEqual(firstSnap.status, "error");
assert.strictEqual(firstSnap.uiState, "error");

probeShouldFail = false;
const retrySnap = await controller.checkHealth();
assert.strictEqual(retrySnap.status, "healthy");
assert.strictEqual(retrySnap.uiState, "empty");
assert.strictEqual(controller.getState().uiState, "empty");

globalThis.fetch = async () =>
  new Response("<html><body>Not API</body></html>", {
    status: 200,
    headers: { "Content-Type": "text/html" }
  });
const htmlController = client.createHealthController();
const htmlSnap = await htmlController.checkHealth();
assert.strictEqual(htmlSnap.status, "error");
assert.strictEqual(htmlSnap.uiState, "error");
assert.ok(htmlSnap.message.length > 0 && !htmlSnap.message.includes("\\u2014"));

globalThis.fetch = async () =>
  new Response(
    JSON.stringify({ success: true, data: { status: "healthy" } }),
    { status: 200, headers: { "Content-Type": "application/json" } }
  );
const recoveredSnap = await htmlController.checkHealth();
assert.strictEqual(recoveredSnap.status, "healthy");
assert.strictEqual(recoveredSnap.uiState, "empty");
"""
    node_env = os.environ.copy()
    node_env["CLIENT_MODULE_URL"] = (
        (FRONTEND_DIR / "src" / "api" / "client.js").resolve().as_uri()
    )
    node_proc = subprocess.run(
        [node_bin, "--input-type=module", "-e", node_esm_probe],
        cwd=FRONTEND_DIR,
        env=node_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert node_proc.returncode == 0, (
        f"Kiểm thử Node ESM cho frontend/src/api/client.js thất bại:\n"
        f"{node_proc.stdout}\n{node_proc.stderr}"
    )

    npm_bin = shutil.which("npm.cmd") or shutil.which("npm")
    assert npm_bin is not None, "Không tìm thấy npm.cmd hoặc npm trên PATH"
    assert (FRONTEND_DIR / "node_modules").is_dir(), (
        "Thiếu frontend/node_modules; bắt buộc cài đặt thư viện trước khi chạy build kiểm định."
    )

    build_env = os.environ.copy()
    build_env.setdefault("VITE_API_BASE_URL", "http://localhost:8000")
    build_proc = subprocess.run(
        [npm_bin, "run", "build"],
        cwd=FRONTEND_DIR,
        env=build_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert build_proc.returncode == 0, (
        f"npm run build thất bại:\n{build_proc.stdout}\n{build_proc.stderr}"
    )
    dist_dir = FRONTEND_DIR / "dist"
    assert (dist_dir / "index.html").is_file(), "Thiếu frontend/dist/index.html sau khi build"
    assert not (dist_dir / "404.html").exists(), "Không được sinh dist/404.html"
    assert not (dist_dir / "_redirects").exists(), "Không được sinh dist/_redirects"


def test_local_runner_static_and_ps_ast_dev_scripts() -> None:
    """Kiểm tra hợp đồng tĩnh của scripts/dev.ps1, scripts/dev.sh và PowerShell AST."""
    dev_ps1_path = REPO_ROOT / "scripts" / "dev.ps1"
    dev_sh_path = REPO_ROOT / "scripts" / "dev.sh"

    ps1_bytes = dev_ps1_path.read_bytes()
    assert b"\r\n" in ps1_bytes and not ps1_bytes.startswith(b"\xef\xbb\xbf")
    assert b"\r" not in ps1_bytes.replace(b"\r\n", b"")
    assert b"\n" not in ps1_bytes.replace(b"\r\n", b"")

    ps1_text = ps1_bytes.decode("utf-8")
    for required_ps1_token in (
        "$PSScriptRoot",
        "npm.cmd",
        "--reload",
        "8000",
        "5173",
        ".env",
        ".env.local",
    ):
        assert required_ps1_token in ps1_text, (
            f"scripts/dev.ps1 thiếu thành phần bắt buộc: {required_ps1_token!r}"
        )
    assert re.search(r"-WorkingDirectory\s+\$BackendDir\b", ps1_text), (
        "scripts/dev.ps1 phải dùng -WorkingDirectory $BackendDir"
    )
    ps1_code_only = _strip_shell_comments(ps1_text)
    assert "--app-dir" not in ps1_code_only, (
        "scripts/dev.ps1 không được truyền --app-dir trong -ArgumentList"
    )
    assert re.search(r"\btaskkill(?:\.exe)?\b", ps1_text, re.IGNORECASE)
    assert re.search(r"\s/T\b", ps1_text, re.IGNORECASE)
    assert re.search(r"\s/F\b", ps1_text, re.IGNORECASE)

    if os.name == "nt":
        ps_bin = (
            shutil.which("powershell.exe")
            or shutil.which("pwsh.exe")
            or shutil.which("pwsh")
        )
        assert ps_bin is not None, "Không tìm thấy PowerShell trên Windows"
        ps_ast_cmd = (
            "$tokens = $null; $errors = $null; "
            "[void][System.Management.Automation.Language.Parser]::ParseFile("
            "$env:DEV_PS1_FILE, [ref]$tokens, [ref]$errors); "
            "if ($errors.Count -gt 0) { "
            "$errors | ForEach-Object { Write-Error $_.ToString() }; exit 1 }"
        )
        ps_env = os.environ.copy()
        ps_env["DEV_PS1_FILE"] = str(dev_ps1_path.resolve())
        ps_proc = subprocess.run(
            [ps_bin, "-NoProfile", "-NonInteractive", "-Command", ps_ast_cmd],
            cwd=REPO_ROOT,
            env=ps_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        assert ps_proc.returncode == 0, (
            f"PowerShell AST phát hiện lỗi cú pháp trong scripts/dev.ps1:\n{ps_proc.stderr}"
        )

    sh_bytes = dev_sh_path.read_bytes()
    assert b"\r" not in sh_bytes and not sh_bytes.startswith(b"\xef\xbb\xbf")
    sh_text = sh_bytes.decode("utf-8")
    for required_sh_token in (
        "BASH_SOURCE",
        "--reload",
        "8000",
        "5173",
        ".env",
        ".env.local",
    ):
        assert required_sh_token in sh_text, (
            f"scripts/dev.sh thiếu thành phần bắt buộc: {required_sh_token!r}"
        )
    assert re.search(r"\btrap\b", sh_text), "scripts/dev.sh phải dùng trap để dọn tiến trình con"

    sh_code_only = _strip_shell_comments(sh_text)
    assert not re.search(r"\bwait\s+-n\b", sh_code_only), (
        "scripts/dev.sh không được dùng wait -n để tương thích Bash 3.2 trên macOS"
    )
    assert not re.search(r"\bdeclare\s+-A\b", sh_code_only), (
        "scripts/dev.sh không được dùng declare -A (Bash 4+)"
    )
    assert not re.search(r"\b(?:mapfile|readarray)\b", sh_code_only), (
        "scripts/dev.sh không được dùng mapfile/readarray (Bash 4+)"
    )


def test_git_bash_syntax_dev_scripts() -> None:
    """Chạy riêng bash -n cho scripts/dev.sh bằng Git Bash hợp lệ."""
    git_bash = _find_valid_git_bash()
    if git_bash is None:
        pytest.skip("Không tìm thấy Git Bash hợp lệ (ngoài WSL stub) để chạy bash -n.")

    proc = subprocess.run(
        [git_bash, "-n", "scripts/dev.sh"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert proc.returncode == 0, f"bash -n scripts/dev.sh thất bại:\n{proc.stderr}"


def test_vps_workflow_script_and_readme_deploy_contracts(tmp_path: Path) -> None:
    """Kiểm tra deploy-backend.sh, GitHub Actions YAML và tài liệu vận hành VPS."""
    deploy_sh_path = REPO_ROOT / "deploy" / "vps" / "deploy-backend.sh"
    deploy_bytes = deploy_sh_path.read_bytes()
    assert b"\r" not in deploy_bytes and not deploy_bytes.startswith(b"\xef\xbb\xbf")
    deploy_sh = deploy_bytes.decode("utf-8")

    assert "set -euo pipefail" in deploy_sh
    for var_name in EXPECTED_DEPLOY_DEFAULT_VARS:
        assert re.search(rf"\b{var_name}=.*\$\{{{var_name}:-", deploy_sh), (
            f"deploy-backend.sh thiếu biến cấu hình mặc định: {var_name}"
        )

    env_check_match = re.search(r"ENVIRONMENT=.*prod", deploy_sh)
    restart_pos = deploy_sh.find("systemctl restart")
    alembic_pos = deploy_sh.find("alembic upgrade head")
    assert env_check_match is not None, (
        "deploy-backend.sh phải kiểm tra ENVIRONMENT=prod|production"
    )
    assert restart_pos != -1, "deploy-backend.sh thiếu bước systemctl restart"
    assert alembic_pos != -1, "deploy-backend.sh thiếu bước alembic upgrade head"
    assert env_check_match.start() < restart_pos, (
        "Kiểm tra ENVIRONMENT phải diễn ra trước khi systemctl restart"
    )
    assert alembic_pos < restart_pos, "alembic upgrade head phải chạy trước khi restart dịch vụ"

    deploy_code_only = _strip_shell_comments(deploy_sh)
    assert not re.search(r"\bcat\b[^\n]*\.env\b", deploy_code_only), (
        "deploy-backend.sh không được in nội dung tệp .env ra log"
    )
    assert "curl" in deploy_sh and "--max-time" in deploy_sh
    assert "success" in deploy_sh and "ready" in deploy_sh and "connected" in deploy_sh
    assert "exit 1" in deploy_sh

    git_bash = _find_valid_git_bash()
    if git_bash is not None:
        fake_vps_dir = tmp_path / "vps_app"
        fake_backend_dir = fake_vps_dir / "backend"
        fake_backend_dir.mkdir(parents=True)
        deploy_env_secret = "DEPLOY_ENV_SECRET_DO_NOT_PRINT_9090"
        (fake_backend_dir / ".env").write_text(
            "ENVIRONMENT=production\n"
            f"JWT_SECRET={deploy_env_secret}\n"
            "ENVIRONMENT=development\n",
            encoding="utf-8",
        )
        fake_bin = tmp_path / "fake_bin"
        fake_bin.mkdir()
        marker_file = tmp_path / "reached_post_guard.marker"
        py_exe_posix = Path(sys.executable).resolve().as_posix()
        (fake_bin / "python3").write_bytes(
            f'#!/usr/bin/env bash\nexec "{py_exe_posix}" "$@"\n'.encode("utf-8")
        )
        (fake_bin / "python3").chmod(0o755)
        marker_posix = marker_file.resolve().as_posix()
        for blocked_cmd in ("alembic", "sudo", "systemctl"):
            shim_path = fake_bin / blocked_cmd
            shim_path.write_bytes(
                f'#!/usr/bin/env bash\necho "{blocked_cmd}" >> "{marker_posix}"\nexit 99\n'.encode(
                    "utf-8"
                )
            )
            shim_path.chmod(0o755)

        guard_env = os.environ.copy()
        guard_env["PATH"] = str(fake_bin.resolve()) + os.pathsep + guard_env.get("PATH", "")
        guard_env["VPS_APP_DIR"] = fake_vps_dir.resolve().as_posix()
        guard_env["BACKEND_DIR"] = fake_backend_dir.resolve().as_posix()

        guard_proc = subprocess.run(
            [git_bash, "deploy/vps/deploy-backend.sh"],
            cwd=REPO_ROOT,
            env=guard_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        combined_guard_out = f"{guard_proc.stdout}\n{guard_proc.stderr}"
        assert guard_proc.returncode != 0, (
            "deploy-backend.sh phải dừng lỗi khi dòng ENVIRONMENT cuối không phải production"
        )
        assert "Python was not found" not in combined_guard_out
        assert not marker_file.exists(), (
            "deploy-backend.sh không được chạy tới alembic hay systemctl khi sai ENVIRONMENT"
        )
        assert deploy_env_secret not in combined_guard_out, (
            "deploy-backend.sh không được in giá trị bí mật từ .env ra stdout/stderr"
        )

    workflow_path = REPO_ROOT / ".github" / "workflows" / "deploy-backend-vps.yml"
    workflow_bytes = workflow_path.read_bytes()
    assert b"\r" not in workflow_bytes and not workflow_bytes.startswith(b"\xef\xbb\xbf")
    workflow_text = workflow_bytes.decode("utf-8")
    assert "git reset --hard" not in workflow_text
    assert "BEGIN OPENSSH PRIVATE KEY" not in workflow_text

    workflow = yaml.safe_load(workflow_text)
    assert isinstance(workflow, dict)
    triggers = workflow.get("on") or workflow.get(True)
    assert isinstance(triggers, dict), "Không đọc được khối trigger 'on' trong workflow YAML"
    assert "workflow_dispatch" in triggers
    push_cfg = triggers.get("push", {})
    assert push_cfg.get("branches") == ["main"]
    push_paths = push_cfg.get("paths", [])
    assert len(push_paths) == 6
    assert set(push_paths) == EXPECTED_WORKFLOW_PATHS

    ssh_step = None
    ssh_job_env: dict[str, object] = {}
    for job in (workflow.get("jobs") or {}).values():
        if not isinstance(job, dict):
            continue
        for step in job.get("steps") or []:
            if isinstance(step, dict) and step.get("uses") == "appleboy/ssh-action@v1.0.3":
                ssh_step = step
                ssh_job_env = dict(job.get("env") or {})
                break

    assert ssh_step is not None, "Thiếu bước triển khai appleboy/ssh-action@v1.0.3"
    merged_env = {
        **(workflow.get("env") or {}),
        **ssh_job_env,
        **(ssh_step.get("env") or {}),
    }
    assert "VPS_APP_DIR" in merged_env, "Bước SSH phải khai báo env.VPS_APP_DIR"

    with_cfg = ssh_step.get("with") or {}
    assert int(with_cfg.get("port")) == 22
    assert with_cfg.get("command_timeout") == "10m"
    envs_list = [item.strip() for item in str(with_cfg.get("envs", "")).split(",") if item.strip()]
    assert "VPS_APP_DIR" in envs_list, "with.envs phải truyền VPS_APP_DIR sang phiên SSH"
    assert with_cfg.get("script_stop") is True

    ssh_script = str(with_cfg.get("script", ""))
    non_empty_script_lines = [
        ln.strip()
        for ln in ssh_script.splitlines()
        if ln.strip() and not ln.lstrip().startswith("#")
    ]
    assert non_empty_script_lines and non_empty_script_lines[0] == "set -euo pipefail", (
        "script của ssh-action phải mở đầu bằng set -euo pipefail"
    )
    assert re.search(r'test\s+-d\s+"?\$\{?VPS_APP_DIR\}?"?', ssh_script), (
        'script SSH phải kiểm tra test -d "$VPS_APP_DIR"'
    )
    cd_match = re.search(r'\bcd\s+"?\$\{?VPS_APP_DIR\}?"?', ssh_script)
    assert cd_match is not None, 'script SSH phải chuyển thư mục cd "$VPS_APP_DIR"'
    fetch_pos = ssh_script.find("git fetch")
    pull_pos = ssh_script.find("git pull --ff-only")
    run_deploy_pos = ssh_script.find("bash deploy/vps/deploy-backend.sh")
    assert fetch_pos != -1 and pull_pos != -1 and run_deploy_pos != -1
    assert cd_match.start() < fetch_pos < pull_pos < run_deploy_pos

    assert "/api/v1/health/live" in workflow_text
    assert "healthy" in workflow_text
    assert "/api/v1/health/ready" in workflow_text
    assert "403" in workflow_text and "404" in workflow_text

    vps_readme_path = REPO_ROOT / "deploy" / "vps" / "README.md"
    vps_readme = vps_readme_path.read_text(encoding="utf-8")
    assert "\u2014" not in vps_readme, "deploy/vps/README.md không được dùng dấu gạch ngang dài"
    assert "BEGIN OPENSSH PRIVATE KEY" not in vps_readme

    required_readme_items = (
        "1 GiB",
        "vm.swappiness=10",
        "fwupd",
        "sudoers",
        "NOPASSWD",
        "systemctl restart organic-backend",
        "--workers 1",
        "--proxy-headers",
        "cloudflared",
        "--protocol http2",
        "22/tcp",
        "NODE_VERSION=22",
        "14",
        "DATABASE_URL",
        "JWT_SECRET",
        "EMAIL_API_KEY",
        "AI_API_KEY",
        "Supabase",
        "7",
    )
    for item in required_readme_items:
        assert item in vps_readme, f"deploy/vps/README.md thiếu nội dung bắt buộc: {item!r}"
    assert re.search(r'--forwarded-allow-ips=["\']?127\.0\.0\.1["\']?', vps_readme), (
        'deploy/vps/README.md thiếu --forwarded-allow-ips="127.0.0.1"'
    )


def test_git_bash_syntax_deploy_contracts() -> None:
    """Chạy riêng bash -n cho deploy/vps/deploy-backend.sh bằng Git Bash hợp lệ."""
    git_bash = _find_valid_git_bash()
    if git_bash is None:
        pytest.skip("Không tìm thấy Git Bash hợp lệ (ngoài WSL stub) để chạy bash -n.")

    proc = subprocess.run(
        [git_bash, "-n", "deploy/vps/deploy-backend.sh"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert proc.returncode == 0, (
        f"bash -n deploy/vps/deploy-backend.sh thất bại:\n{proc.stderr}"
    )
