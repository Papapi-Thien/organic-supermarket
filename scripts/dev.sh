#!/usr/bin/env bash
# Khởi chạy đồng thời Backend FastAPI (127.0.0.1:8000) và Frontend Vite (http://localhost:5173) trên macOS và Linux.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
BACKEND_DIR="${REPO_ROOT}/backend"
FRONTEND_DIR="${REPO_ROOT}/frontend"

if [ ! -f "${BACKEND_DIR}/.env" ]; then
  echo "[Thiếu cấu hình] Chưa tìm thấy tệp backend/.env." >&2
  echo "Hãy sao chép từ tệp mẫu rồi điền thông tin kết nối:" >&2
  echo "  cp backend/.env.example backend/.env" >&2
  exit 1
fi

if [ ! -f "${FRONTEND_DIR}/.env.local" ]; then
  echo "[Thiếu cấu hình] Chưa tìm thấy tệp frontend/.env.local." >&2
  echo "Hãy sao chép từ tệp mẫu:" >&2
  echo "  cp frontend/.env.example frontend/.env.local" >&2
  exit 1
fi

BACKEND_PYTHON=""
if [ -x "${BACKEND_DIR}/.venv/bin/python" ]; then
  BACKEND_PYTHON="${BACKEND_DIR}/.venv/bin/python"
elif [ -x "${BACKEND_DIR}/.venv/Scripts/python.exe" ]; then
  BACKEND_PYTHON="${BACKEND_DIR}/.venv/Scripts/python.exe"
fi

if [ ! -d "${BACKEND_DIR}/.venv" ] || [ -z "${BACKEND_PYTHON}" ]; then
  echo "[Thiếu môi trường Python] Chưa tìm thấy môi trường ảo backend/.venv." >&2
  echo "Hãy tạo môi trường ảo Python 3.12 và cài đặt thư viện:" >&2
  echo "  python3 -m venv backend/.venv" >&2
  echo "  backend/.venv/bin/pip install -r backend/requirements-dev.txt" >&2
  exit 1
fi

if [ ! -d "${FRONTEND_DIR}/node_modules" ]; then
  echo "[Thiếu thư viện giao diện] Chưa tìm thấy thư mục frontend/node_modules." >&2
  echo "Hãy cài đặt gói phụ thuộc cho giao diện:" >&2
  echo "  (cd frontend && npm install)" >&2
  exit 1
fi

if ! command -v npm >/dev/null 2>&1; then
  echo "[Thiếu công cụ] Không tìm thấy lệnh npm trong PATH. Vui lòng cài đặt Node.js 22 LTS." >&2
  exit 1
fi

is_port_busy() {
  local port="$1"
  if command -v lsof >/dev/null 2>&1; then
    if lsof -nP -iTCP:"${port}" -sTCP:LISTEN >/dev/null 2>&1; then
      return 0
    fi
  fi
  if "${BACKEND_PYTHON}" -c "
import socket, sys
port = int(sys.argv[1])
for family, host in ((socket.AF_INET, '127.0.0.1'), (socket.AF_INET6, '::1')):
    try:
        s = socket.socket(family, socket.SOCK_STREAM)
        s.settimeout(0.25)
        if s.connect_ex((host, port)) == 0:
            s.close()
            sys.exit(0)
        s.close()
    except OSError:
        pass
sys.exit(1)
" "${port}" >/dev/null 2>&1; then
    return 0
  fi
  return 1
}

for PORT in 8000 5173; do
  if is_port_busy "${PORT}"; then
    echo "[Cổng đang bận] Cổng ${PORT} đang được sử dụng bởi một tiến trình cũ." >&2
    echo "Hãy kiểm tra và tắt tiến trình đang giữ cổng ${PORT} trước khi chạy lại:" >&2
    echo "  lsof -nP -iTCP:${PORT} -sTCP:LISTEN" >&2
    echo "  kill <PID>" >&2
    exit 1
  fi
done

BACKEND_PID=""
FRONTEND_PID=""
CLEANED_UP=0

cleanup() {
  if [ "${CLEANED_UP}" -eq 1 ]; then
    return
  fi
  CLEANED_UP=1
  echo ""
  echo "Đang dừng các tiến trình con (Backend và Frontend)..."
  for pid in "${FRONTEND_PID}" "${BACKEND_PID}"; do
    if [ -n "${pid}" ] && kill -0 "${pid}" 2>/dev/null; then
      if command -v pkill >/dev/null 2>&1; then
        pkill -TERM -P "${pid}" 2>/dev/null || true
      fi
      kill -TERM "${pid}" 2>/dev/null || true
    fi
  done
  for pid in "${FRONTEND_PID}" "${BACKEND_PID}"; do
    if [ -n "${pid}" ]; then
      wait "${pid}" 2>/dev/null || true
    fi
  done
}

trap cleanup INT TERM EXIT

echo "Đang khởi động Backend FastAPI tại http://127.0.0.1:8000 (Swagger: http://127.0.0.1:8000/docs)..."
(
  cd "${BACKEND_DIR}"
  exec "${BACKEND_PYTHON}" -m uvicorn app.main:app --app-dir "${BACKEND_DIR}" --reload --host 127.0.0.1 --port 8000
) &
BACKEND_PID=$!

echo "Đang khởi động Frontend Vite tại http://localhost:5173..."
(
  cd "${FRONTEND_DIR}"
  exec npm run dev
) &
FRONTEND_PID=$!

echo "Hệ thống đã khởi chạy. Mở trình duyệt tại: http://localhost:5173 (Bấm Ctrl + C để dừng cả hai)."

while kill -0 "${BACKEND_PID}" 2>/dev/null && kill -0 "${FRONTEND_PID}" 2>/dev/null; do
  sleep 1
done

EXIT_CODE=0
if ! kill -0 "${BACKEND_PID}" 2>/dev/null; then
  wait "${BACKEND_PID}" || EXIT_CODE=$?
  echo "[Dừng sớm] Tiến trình Backend đã kết thúc (mã thoát ${EXIT_CODE})." >&2
elif ! kill -0 "${FRONTEND_PID}" 2>/dev/null; then
  wait "${FRONTEND_PID}" || EXIT_CODE=$?
  echo "[Dừng sớm] Tiến trình Frontend đã kết thúc (mã thoát ${EXIT_CODE})." >&2
fi

exit "${EXIT_CODE}"
