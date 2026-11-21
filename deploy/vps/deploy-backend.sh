#!/usr/bin/env bash
# Script triển khai Backend FastAPI trên CloudFly VPS (Ubuntu 24.04).
set -euo pipefail

VPS_APP_DIR="${VPS_APP_DIR:-/opt/organic-store}"
BACKEND_DIR="${BACKEND_DIR:-${VPS_APP_DIR}/backend}"
BACKEND_SERVICE_NAME="${BACKEND_SERVICE_NAME:-organic-backend}"
READINESS_URL="${READINESS_URL:-http://127.0.0.1:8000/api/v1/health/ready}"
READINESS_INITIAL_DELAY_SECONDS="${READINESS_INITIAL_DELAY_SECONDS:-5}"
READINESS_MAX_ATTEMPTS="${READINESS_MAX_ATTEMPTS:-3}"
READINESS_PERIOD_SECONDS="${READINESS_PERIOD_SECONDS:-5}"
READINESS_TIMEOUT_SECONDS="${READINESS_TIMEOUT_SECONDS:-6}"

PYTHON_SYSTEM=""
if command -v python3 >/dev/null 2>&1 && python3 -c "import sys" >/dev/null 2>&1; then
  PYTHON_SYSTEM="python3"
elif command -v python >/dev/null 2>&1 && python -c "import sys" >/dev/null 2>&1; then
  PYTHON_SYSTEM="python"
else
  echo "[Lỗi triển khai] Không tìm thấy trình thông dịch Python hệ thống để kiểm tra cấu hình." >&2
  exit 1
fi

# Bước 0: Kiểm tra tệp cấu hình môi trường thật theo đúng thứ tự dòng cuối cùng thắng (ENVIRONMENT=production) mà không in nội dung .env.
if [ ! -f "$BACKEND_DIR/.env" ]; then
  echo "[Lỗi triển khai] Chưa tìm thấy tệp cấu hình môi trường tại $BACKEND_DIR/.env." >&2
  exit 1
fi

if ! "$PYTHON_SYSTEM" -c '
import sys

if hasattr(sys.stdin, "reconfigure"):
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")

env_value = None
for idx, raw_line in enumerate(sys.stdin):
    if idx == 0:
        raw_line = raw_line.lstrip("\ufeff")
    line = raw_line.strip()
    if not line or line.startswith("#"):
        continue
    if line.startswith("export ") or line.startswith("export\t"):
        line = line[6:].strip()
    if "=" not in line:
        continue
    key, raw_val = line.split("=", 1)
    if key.strip() != "ENVIRONMENT":
        continue
    val = raw_val.strip()
    if val and val[0] in ("\"", "\x27"):
        quote = val[0]
        end_idx = val.find(quote, 1)
        val = val[1:end_idx] if end_idx != -1 else val[1:]
    else:
        for pos, ch in enumerate(val):
            if ch == "#" and (pos == 0 or val[pos - 1].isspace()):
                val = val[:pos].rstrip()
                break
    env_value = val.strip()

if (env_value or "").lower() not in {"prod", "production"}:
    sys.exit(1)
' < "$BACKEND_DIR/.env"; then
  echo "[Lỗi triển khai] Giá trị hiệu lực cuối cùng của ENVIRONMENT trong $BACKEND_DIR/.env phải là ENVIRONMENT=production (hoặc prod) trước khi triển khai." >&2
  exit 1
fi

# Bước 1: Chuyển vào thư mục backend, kích hoạt môi trường ảo, cài thư viện và xác nhận Settings production khởi tạo sạch.
cd "$BACKEND_DIR"

if [ -f ".venv/bin/activate" ]; then
  # shellcheck disable=SC1091
  source ".venv/bin/activate"
elif [ -f "${VPS_APP_DIR}/.venv/bin/activate" ]; then
  # shellcheck disable=SC1091
  source "${VPS_APP_DIR}/.venv/bin/activate"
else
  echo "[Lỗi triển khai] Không tìm thấy môi trường ảo Python (.venv) tại $BACKEND_DIR hoặc $VPS_APP_DIR." >&2
  exit 1
fi

pip install -r requirements.txt

if ! python -c '
import sys
try:
    from app.config import get_settings
    s = get_settings()
    if hasattr(s, "is_production"):
        assert s.is_production
    else:
        assert s.ENVIRONMENT.strip().lower() in {"prod", "production"}
except Exception:
    sys.exit(1)
' >/dev/null 2>&1; then
  echo "[Lỗi triển khai] Khởi tạo cấu hình ứng dụng ở chế độ production thất bại. Vui lòng kiểm tra lại các biến bắt buộc trong tệp .env trên VPS." >&2
  exit 1
fi

# Bước 2: Chạy nâng cấp lược đồ cơ sở dữ liệu PostgreSQL qua Alembic.
alembic upgrade head

# Bước 3: Khởi động lại dịch vụ systemd.
sudo systemctl restart "$BACKEND_SERVICE_NAME"

# Bước 4: Kiểm tra sức khỏe nội bộ (readiness) sau khi dịch vụ khởi động lại.
sleep "$READINESS_INITIAL_DELAY_SECONDS"

attempt=1
while [ "$attempt" -le "$READINESS_MAX_ATTEMPTS" ]; do
  curl_exit=0
  response="$(curl --silent --show-error --max-time "$READINESS_TIMEOUT_SECONDS" -w $'\n%{http_code}' "$READINESS_URL")" || curl_exit=$?

  if [ "$curl_exit" -eq 0 ]; then
    http_code="${response##*$'\n'}"
    body="${response%$'\n'*}"

    if [ "$http_code" = "200" ]; then
      json_ok=0
      printf '%s' "$body" | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(1)
is_ready = (
    isinstance(data, dict)
    and data.get("success") is True
    and isinstance(data.get("data"), dict)
    and data.get("data", {}).get("status") == "ready"
    and data.get("data", {}).get("database") == "connected"
)
sys.exit(0 if is_ready else 1)
' || json_ok=$?

      if [ "$json_ok" -eq 0 ]; then
        echo "Triển khai thành công: dịch vụ $BACKEND_SERVICE_NAME đã sẵn sàng và kết nối CSDL ổn định (lần thử $attempt/$READINESS_MAX_ATTEMPTS)."
        exit 0
      fi
    fi
  fi

  echo "Lần kiểm tra readiness $attempt/$READINESS_MAX_ATTEMPTS chưa sẵn sàng (curl_exit=$curl_exit)." >&2
  if [ "$attempt" -lt "$READINESS_MAX_ATTEMPTS" ]; then
    sleep "$READINESS_PERIOD_SECONDS"
  fi
  attempt=$((attempt + 1))
done

echo "[Lỗi triển khai] Dịch vụ $BACKEND_SERVICE_NAME không vượt qua kiểm tra sức khỏe sau $READINESS_MAX_ATTEMPTS lần thử." >&2
exit 1
