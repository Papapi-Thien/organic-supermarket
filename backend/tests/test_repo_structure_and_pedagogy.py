"""Kiểm thử cấu trúc kho mã nguồn, ranh giới sư phạm Buổi 2 và kiến trúc đồng bộ."""

import ast
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

BACKEND_TARGET_FILES: tuple[str, ...] = (
    "backend/.env.example",
    "backend/requirements.txt",
    "backend/requirements-dev.txt",
    "backend/pyproject.toml",
    "backend/alembic.ini",
    "backend/alembic/env.py",
    "backend/alembic/script.py.mako",
    "backend/alembic/versions/0001_starter_rls_baseline.py",
    "backend/app/__init__.py",
    "backend/app/config.py",
    "backend/app/database.py",
    "backend/app/security.py",
    "backend/app/scheduler.py",
    "backend/app/main.py",
    "backend/app/models/__init__.py",
    "backend/app/models/base.py",
    "backend/app/models/app_metadata.py",
    "backend/app/schemas/__init__.py",
    "backend/app/schemas/common.py",
    "backend/app/schemas/auth.py",
    "backend/app/routers/__init__.py",
    "backend/app/routers/health.py",
    "backend/app/services/__init__.py",
    "backend/app/services/health_service.py",
    "backend/app/integrations/__init__.py",
    "backend/app/integrations/email_client.py",
    "backend/app/integrations/llm_client.py",
)

BACKEND_TEST_FILES: tuple[str, ...] = (
    "backend/tests/__init__.py",
    "backend/tests/conftest.py",
    "backend/tests/test_repo_structure_and_pedagogy.py",
    "backend/tests/test_backend_health_and_security.py",
    "backend/tests/test_sample_data_and_dates.py",
    "backend/tests/test_frontend_and_ops_contracts.py",
)

FRONTEND_TARGET_FILES: tuple[str, ...] = (
    "frontend/.env.example",
    "frontend/package.json",
    "frontend/package-lock.json",
    "frontend/index.html",
    "frontend/vite.config.js",
    "frontend/tailwind.config.js",
    "frontend/postcss.config.js",
    "frontend/src/style.css",
    "frontend/src/main.js",
    "frontend/src/App.vue",
    "frontend/src/router/index.js",
    "frontend/src/api/client.js",
    "frontend/src/components/StatusBadge.vue",
    "frontend/src/views/HomeView.vue",
)

OPS_DATA_DOC_FILES: tuple[str, ...] = (
    "sample-data/organic_inventory_sample.csv",
    "scripts/refresh_sample_dates.py",
    "scripts/dev.ps1",
    "scripts/dev.sh",
    "deploy/vps/deploy-backend.sh",
    "deploy/vps/README.md",
    ".github/workflows/deploy-backend-vps.yml",
    "README.md",
)

ALL_55_TARGET_FILES: tuple[str, ...] = (
    BACKEND_TARGET_FILES
    + BACKEND_TEST_FILES
    + FRONTEND_TARGET_FILES
    + OPS_DATA_DOC_FILES
)

EXPECTED_BACKEND_ENV_KEYS: list[str] = [
    "APP_NAME",
    "ENVIRONMENT",
    "API_V1_PREFIX",
    "CORS_ORIGINS",
    "DATABASE_URL",
    "DB_POOL_SIZE",
    "DB_MAX_OVERFLOW",
    "JWT_SECRET",
    "JWT_ALGORITHM",
    "JWT_EXPIRE_MINUTES",
    "SCHEDULER_ENABLED",
    "APP_TIMEZONE",
    "ALERT_CRON_HOUR",
    "ALERT_CRON_MINUTE",
    "EMAIL_PROVIDER",
    "EMAIL_API_URL",
    "EMAIL_API_KEY",
    "EMAIL_FROM",
    "EMAIL_ALERT_TO",
    "EMAIL_TIMEOUT_SECONDS",
    "AI_BASE_URL",
    "AI_API_KEY",
    "AI_MODEL",
    "AI_TIMEOUT_SECONDS",
]

FORBIDDEN_CURRICULUM_ENTITIES: set[str] = {
    "product",
    "products",
    "lot",
    "lots",
    "order",
    "orders",
    "order_item",
    "order_items",
    "user",
    "users",
    "suggestion",
    "suggestions",
    "feedback",
    "feedbacks",
}


def _parse_env_file_entries(path: Path) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        assert "=" in stripped, f"Dòng cấu hình không hợp lệ trong {path}: {raw_line!r}"
        key, value = stripped.split("=", 1)
        entries.append((key.strip(), value.strip()))
    return entries


def _normalize_pkg_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _parse_requirement_packages(path: Path) -> tuple[list[str], set[str]]:
    raw_lines = [
        ln.strip()
        for ln in path.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.lstrip().startswith("#")
    ]
    packages: set[str] = set()
    for line in raw_lines:
        if line.startswith("-r ") or line.startswith("--"):
            continue
        match = re.match(r"^([A-Za-z0-9_.-]+)", line)
        assert match is not None, f"Không đọc được tên gói từ dòng {line!r} trong {path}"
        packages.add(_normalize_pkg_name(match.group(1)))
    return raw_lines, packages


def test_repo_55_files_and_eol_pedagogy() -> None:
    """Xác nhận đủ 55 tệp đích, không rỗng và tuân thủ chuẩn xuống dòng LF/CRLF."""
    assert len(BACKEND_TARGET_FILES) == 27
    assert len(BACKEND_TEST_FILES) == 6
    assert len(FRONTEND_TARGET_FILES) == 14
    assert len(OPS_DATA_DOC_FILES) == 8
    assert len(ALL_55_TARGET_FILES) == 55

    missing = [rel for rel in ALL_55_TARGET_FILES if not (REPO_ROOT / rel).is_file()]
    assert not missing, f"Thiếu các tệp bắt buộc trong kho mã nguồn: {missing}"

    for rel in ALL_55_TARGET_FILES:
        file_path = REPO_ROOT / rel
        raw = file_path.read_bytes()
        assert len(raw) > 0, f"Tệp {rel} không được để rỗng 0 byte"
        assert not raw.startswith(b"\xef\xbb\xbf"), f"Tệp {rel} không được chứa UTF-8 BOM"
        raw.decode("utf-8")

        if rel == "scripts/dev.ps1":
            assert b"\r\n" in raw, "scripts/dev.ps1 bắt buộc dùng chuẩn xuống dòng CRLF"
            stripped_crlf = raw.replace(b"\r\n", b"")
            assert b"\r" not in stripped_crlf, "scripts/dev.ps1 có ký tự CR đứng lẻ"
            assert b"\n" not in stripped_crlf, "scripts/dev.ps1 có dòng LF lẫn vào CRLF"
        else:
            assert b"\r" not in raw, f"Tệp {rel} bắt buộc dùng chuẩn xuống dòng LF thuần"
            assert b"\n" in raw, f"Tệp {rel} thiếu ký tự kết thúc dòng LF"


def test_readme_and_env_examples_pedagogy() -> None:
    """Kiểm tra nội dung hướng dẫn README gốc và danh sách khóa mẫu .env.example."""
    readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    required_snippets = (
        "scripts\\dev.ps1",
        "scripts/dev.sh",
        "refresh_sample_dates.py",
        "AGENTS.md",
        "PRD.md",
        "NOTES.md",
        "http://localhost:5173",
        "Python 3.12",
        "Node",
    )
    for snippet in required_snippets:
        assert snippet in readme_text, f"README.md thiếu thông tin bắt buộc: {snippet!r}"

    assert "22" in readme_text or "20.19" in readme_text, (
        "README.md phải nêu phiên bản Node 22 hoặc >= 20.19"
    )
    assert "\u2014" not in readme_text, "README.md không được dùng dấu gạch ngang dài"

    fe_entries = _parse_env_file_entries(REPO_ROOT / "frontend" / ".env.example")
    assert fe_entries == [("VITE_API_BASE_URL", "http://localhost:8000")], (
        f"frontend/.env.example phải chứa đúng 1 biến VITE_API_BASE_URL: {fe_entries}"
    )

    be_entries = _parse_env_file_entries(REPO_ROOT / "backend" / ".env.example")
    be_keys = [key for key, _ in be_entries]
    assert len(be_keys) == 24, f"backend/.env.example phải có đúng 24 khóa, thực tế: {len(be_keys)}"
    assert len(set(be_keys)) == 24, f"backend/.env.example có khóa bị trùng lặp: {be_keys}"
    assert set(be_keys) == set(EXPECTED_BACKEND_ENV_KEYS), (
        f"Danh sách khóa trong backend/.env.example lệch chuẩn: "
        f"{set(be_keys) ^ set(EXPECTED_BACKEND_ENV_KEYS)}"
    )


def test_curriculum_scope_zero_premature_entities_pedagogy() -> None:
    """Đảm bảo Starter Buổi 2 chưa tạo sớm thực thể nghiệp vụ hoặc route đăng nhập."""
    scanned_dirs = (
        REPO_ROOT / "backend" / "app" / "models",
        REPO_ROOT / "backend" / "app" / "schemas",
        REPO_ROOT / "backend" / "app" / "routers",
        REPO_ROOT / "backend" / "app" / "services",
        REPO_ROOT / "backend" / "alembic" / "versions",
        REPO_ROOT / "frontend" / "src" / "views",
    )
    for directory in scanned_dirs:
        assert directory.is_dir(), f"Thiếu thư mục cấu trúc chuẩn: {directory}"
        for item in directory.iterdir():
            if not item.is_file():
                continue
            stem_lower = item.stem.lower()
            normalized_view = re.sub(r"_?view$", "", stem_lower)
            assert stem_lower not in FORBIDDEN_CURRICULUM_ENTITIES, (
                f"Phát hiện tệp vượt phạm vi Buổi 2: {item}"
            )
            assert normalized_view not in FORBIDDEN_CURRICULUM_ENTITIES | {"login"}, (
                f"Phát hiện màn hình vượt phạm vi Buổi 2: {item}"
            )
            assert "order_item" not in stem_lower and "order_items" not in stem_lower, (
                f"Phát hiện tệp order_items vượt phạm vi Buổi 2: {item}"
            )
            tokens = set(stem_lower.split("_"))
            overlap = tokens & FORBIDDEN_CURRICULUM_ENTITIES
            assert not overlap, f"Tên tệp {item.name} chứa thực thể Buổi 3+: {overlap}"

    py_targets = list((REPO_ROOT / "backend" / "app").rglob("*.py")) + list(
        (REPO_ROOT / "backend" / "alembic").rglob("*.py")
    )
    tablename_pattern = re.compile(r'__tablename__\s*(?::[^=]+)?=\s*["\']([a-zA-Z0-9_.]+)["\']')
    create_table_sql_pattern = re.compile(
        r"CREATE\s+TABLE(?:\s+IF\s+NOT\s+EXISTS)?\s+(?:public\.)?[\"`']?([a-zA-Z0-9_]+)[\"`']?",
        re.IGNORECASE,
    )
    op_create_table_pattern = re.compile(r'op\.create_table\(\s*["\']([a-zA-Z0-9_.]+)["\']')

    for py_file in py_targets:
        source = py_file.read_text(encoding="utf-8")
        found_tables: list[str] = []
        found_tables.extend(tablename_pattern.findall(source))
        found_tables.extend(create_table_sql_pattern.findall(source))
        found_tables.extend(op_create_table_pattern.findall(source))
        for raw_table in found_tables:
            clean_table = raw_table.split(".")[-1].lower()
            assert clean_table not in FORBIDDEN_CURRICULUM_ENTITIES, (
                f"Phát hiện bảng {clean_table!r} vượt phạm vi Buổi 2 trong {py_file}"
            )

    from app.main import create_app
    from app.models.app_metadata import AppMetadata
    from app.models.base import Base

    assert AppMetadata.__tablename__ == "app_metadata"
    for table_key in Base.metadata.tables:
        short_name = table_key.split(".")[-1].lower()
        assert short_name not in FORBIDDEN_CURRICULUM_ENTITIES, (
            f"Metadata SQLAlchemy chứa bảng vượt phạm vi Buổi 2: {table_key}"
        )

    starter_app = create_app()
    route_paths = [getattr(route, "path", "") for route in starter_app.routes]
    assert "/api/v1/auth/login" not in route_paths, (
        "Starter Buổi 2 không được mở sẵn endpoint /api/v1/auth/login"
    )
    for path in route_paths:
        assert not path.endswith("/auth/login"), f"Phát hiện route login sớm: {path}"
        segments = [
            seg.lower()
            for seg in path.split("/")
            if seg and not seg.startswith("{")
        ]
        forbidden_hit = set(segments) & FORBIDDEN_CURRICULUM_ENTITIES
        assert not forbidden_hit, f"Route {path} chứa thực thể vượt phạm vi Buổi 2: {forbidden_hit}"


def test_head_files_immutability_pedagogy() -> None:
    """Xác nhận các tệp quy chuẩn gốc trên HEAD không bị chỉnh sửa."""
    immutable_paths = [
        "AGENTS.md",
        "CLAUDE.md",
        "PRD.md",
        "NOTES.md",
        ".gitignore",
        ".gitattributes",
        ".agents/",
    ]
    proc = subprocess.run(
        ["git", "diff", "--name-only", "HEAD", "--", *immutable_paths],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert proc.returncode == 0, f"Lỗi khi chạy git diff kiểm tra HEAD: {proc.stderr}"
    changed = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    assert not changed, f"Các tệp gốc bất biến trên HEAD đã bị sửa đổi: {changed}"


def test_backend_requirements_and_sync_architecture() -> None:
    """Kiểm tra gói thư viện tối giản và kiến trúc đồng bộ 100% trong backend/app."""
    runtime_lines, runtime_pkgs = _parse_requirement_packages(
        REPO_ROOT / "backend" / "requirements.txt"
    )
    expected_runtime_pkgs = {
        "fastapi",
        "uvicorn",
        "pydantic",
        "pydantic-settings",
        "sqlalchemy",
        "psycopg",
        "alembic",
        "pyjwt",
        "bcrypt",
        "apscheduler",
        "tzdata",
        "httpx",
        "python-multipart",
    }
    forbidden_runtime_pkgs = {"pytest", "ruff", "pyyaml", "asyncpg", "sqlmodel"}

    assert forbidden_runtime_pkgs.isdisjoint(runtime_pkgs), (
        f"requirements.txt chứa gói bị cấm: {runtime_pkgs & forbidden_runtime_pkgs}"
    )
    assert runtime_pkgs == expected_runtime_pkgs, (
        f"Tập gói trong requirements.txt lệch chuẩn: {runtime_pkgs ^ expected_runtime_pkgs}"
    )
    joined_runtime = "\n".join(runtime_lines).lower()
    assert "psycopg[binary]" in joined_runtime, (
        "requirements.txt phải dùng psycopg[binary] v3 cho kết nối đồng bộ"
    )

    dev_lines, dev_pkgs = _parse_requirement_packages(
        REPO_ROOT / "backend" / "requirements-dev.txt"
    )
    assert any(
        re.match(r"^-r\s+(?:\./)?requirements\.txt$", ln) for ln in dev_lines
    ), "requirements-dev.txt phải kế thừa -r requirements.txt"
    for required_dev_pkg in ("pytest", "httpx", "ruff", "pyyaml"):
        assert required_dev_pkg in dev_pkgs, (
            f"requirements-dev.txt thiếu gói công cụ kiểm thử/lint: {required_dev_pkg}"
        )
    assert {"asyncpg", "sqlmodel"}.isdisjoint(dev_pkgs)

    app_py_files = sorted((REPO_ROOT / "backend" / "app").rglob("*.py"))
    assert len(app_py_files) >= 19
    for py_file in app_py_files:
        rel_posix = py_file.relative_to(REPO_ROOT).as_posix()
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=rel_posix)
        for node in ast.walk(tree):
            if isinstance(node, ast.AsyncFunctionDef):
                assert rel_posix == "backend/app/main.py" and node.name == "lifespan", (
                    f"Phát hiện async def {node.name!r} trái quy chuẩn đồng bộ "
                    f"tại {rel_posix}:{node.lineno}"
                )
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0].lower()
                    assert root_mod not in {"asyncpg", "sqlmodel"}, (
                        f"Phát hiện import {alias.name!r} bị cấm tại {rel_posix}:{node.lineno}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                root_mod = node.module.split(".")[0].lower()
                assert root_mod not in {"asyncpg", "sqlmodel"}, (
                    f"Phát hiện from {node.module!r} import bị cấm tại {rel_posix}:{node.lineno}"
                )
