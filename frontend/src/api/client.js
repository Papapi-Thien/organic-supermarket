export const AUTH_EXPIRED_REDIRECT_PATH = "/login";

const AUTH_SESSION_STORAGE_KEY = "organic_store_session_ref";
const VIETNAMESE_CHAR_PATTERN =
  /[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]/i;

let memoryAuthToken = null;
let unauthorizedHandler = null;

function getSafeLocalStorage() {
  try {
    const storage = globalThis.localStorage;
    if (
      storage &&
      typeof storage.getItem === "function" &&
      typeof storage.setItem === "function" &&
      typeof storage.removeItem === "function"
    ) {
      return storage;
    }
  } catch {
    return null;
  }
  return null;
}

export function getApiBaseUrl() {
  const rawUrl =
    import.meta.env?.VITE_API_BASE_URL ??
    globalThis.__VITE_API_BASE_URL_TEST__ ??
    globalThis.VITE_API_BASE_URL ??
    globalThis.process?.env?.VITE_API_BASE_URL ??
    "";
  return String(rawUrl).trim().replace(/\/+$/, "");
}

export function getAuthToken() {
  const storage = getSafeLocalStorage();
  if (storage) {
    try {
      const value = storage.getItem(AUTH_SESSION_STORAGE_KEY);
      if (typeof value === "string" && value.trim() !== "") {
        return value.trim();
      }
      return null;
    } catch {
      return memoryAuthToken;
    }
  }
  return memoryAuthToken;
}

export function setAuthToken(token) {
  const normalized = typeof token === "string" ? token.trim() : "";
  if (!normalized) {
    clearAuthSession();
    return;
  }
  memoryAuthToken = normalized;
  const storage = getSafeLocalStorage();
  if (storage) {
    try {
      storage.setItem(AUTH_SESSION_STORAGE_KEY, normalized);
    } catch {
      // Giữ phiên đăng nhập tạm trong bộ nhớ tiến trình khi trình duyệt chặn lưu trữ cục bộ
    }
  }
}

export function clearAuthSession() {
  memoryAuthToken = null;
  const storage = getSafeLocalStorage();
  if (storage) {
    try {
      storage.removeItem(AUTH_SESSION_STORAGE_KEY);
    } catch {
      // Bỏ qua lỗi khi bộ nhớ trình duyệt không khả dụng
    }
  }
}

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = typeof handler === "function" ? handler : null;
}

function extractPayloadMessage(payload) {
  if (!payload || typeof payload !== "object") {
    return "";
  }

  if (typeof payload.detail === "string" && payload.detail.trim() !== "") {
    return payload.detail.trim();
  }

  if (Array.isArray(payload.detail) && payload.detail.length > 0) {
    const items = payload.detail
      .map((entry) => {
        if (typeof entry === "string") {
          return entry.trim();
        }
        if (entry && typeof entry.msg === "string") {
          return entry.msg.trim();
        }
        return "";
      })
      .filter(Boolean);

    if (items.length > 0) {
      return items.join("; ");
    }
  }

  if (typeof payload.message === "string" && payload.message.trim() !== "") {
    return payload.message.trim();
  }

  return "";
}

export function mapHttpErrorToVietnamese(status, payload = null) {
  const numericStatus = typeof status === "number" ? status : 0;

  if (numericStatus === 401) {
    return "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại để tiếp tục.";
  }

  if (numericStatus === 403) {
    return "Bạn không có quyền thực hiện thao tác này.";
  }

  if (numericStatus === 400 || numericStatus === 422) {
    const detail = extractPayloadMessage(payload);
    if (detail) {
      return `Dữ liệu chưa hợp lệ: ${detail}`;
    }
    return "Thông tin gửi lên chưa hợp lệ. Vui lòng kiểm tra lại dữ liệu vừa nhập.";
  }

  if (numericStatus >= 500) {
    return "Máy chủ đang bận hoặc gặp sự cố tạm thời. Vui lòng thử lại sau ít phút.";
  }

  if (!numericStatus || numericStatus <= 0) {
    return "Không thể kết nối tới máy chủ. Vui lòng kiểm tra mạng hoặc cấu hình VITE_API_BASE_URL rồi thử lại.";
  }

  const fallbackDetail = extractPayloadMessage(payload);
  if (fallbackDetail) {
    return fallbackDetail;
  }

  return `Yêu cầu chưa thực hiện được (mã ${numericStatus}). Vui lòng thử lại sau.`;
}

function buildHeaders(rawHeaders, body, token) {
  const headers = {};

  if (rawHeaders) {
    if (typeof rawHeaders.forEach === "function") {
      rawHeaders.forEach((value, key) => {
        headers[key] = value;
      });
    } else if (Array.isArray(rawHeaders)) {
      for (const [key, value] of rawHeaders) {
        if (key) {
          headers[key] = value;
        }
      }
    } else if (typeof rawHeaders === "object") {
      Object.assign(headers, rawHeaders);
    }
  }

  const hasHeader = (targetName) => {
    const lowerTarget = targetName.toLowerCase();
    return Object.keys(headers).some((key) => key.toLowerCase() === lowerTarget);
  };

  if (!hasHeader("accept")) {
    headers.Accept = "application/json";
  }

  if (
    body !== undefined &&
    body !== null &&
    typeof body === "string" &&
    !hasHeader("content-type")
  ) {
    headers["Content-Type"] = "application/json";
  }

  if (token && !hasHeader("authorization")) {
    headers.Authorization = `Bearer ${token}`;
  }

  return headers;
}

export async function apiRequest(path, options = {}) {
  const baseUrl = getApiBaseUrl();
  if (!baseUrl) {
    const missingUrlError = new Error(
      "Chưa cấu hình địa chỉ máy chủ API. Vui lòng kiểm tra biến VITE_API_BASE_URL trong tệp cấu hình môi trường."
    );
    missingUrlError.status = 0;
    throw missingUrlError;
  }

  const normalizedPath = String(path || "").startsWith("/")
    ? String(path)
    : `/${String(path || "")}`;
  const url = `${baseUrl}${normalizedPath}`;
  const token = getAuthToken();
  const headers = buildHeaders(options.headers, options.body, token);

  let response;
  try {
    response = await globalThis.fetch(url, {
      ...options,
      method: options.method || "GET",
      headers,
    });
  } catch (cause) {
    const networkMessage = mapHttpErrorToVietnamese(0, null);
    const networkError = new Error(networkMessage, { cause });
    networkError.status = 0;
    throw networkError;
  }

  let payload = null;
  try {
    if (typeof response.text === "function") {
      const rawBody = await response.text();
      payload = rawBody ? JSON.parse(rawBody) : null;
    } else if (typeof response.json === "function") {
      payload = await response.json();
    }
  } catch {
    payload = null;
  }

  const status =
    typeof response.status === "number"
      ? response.status
      : response.ok
        ? 200
        : 500;
  const isSuccess =
    typeof response.ok === "boolean" ? response.ok : status >= 200 && status < 300;

  if (!isSuccess) {
    const message = mapHttpErrorToVietnamese(status, payload);

    if (status === 401) {
      clearAuthSession();
      if (typeof unauthorizedHandler === "function") {
        unauthorizedHandler({
          redirectTo: AUTH_EXPIRED_REDIRECT_PATH,
          message,
        });
      }
      const authError = new Error(message);
      authError.status = 401;
      authError.redirectTo = AUTH_EXPIRED_REDIRECT_PATH;
      authError.payload = payload;
      throw authError;
    }

    const httpError = new Error(message);
    httpError.status = status;
    httpError.payload = payload;
    throw httpError;
  }

  return payload;
}

export function fetchHealthLive() {
  return apiRequest("/api/v1/health/live", { method: "GET" });
}

export function fetchLots({ search = "", status = "all" } = {}) {
  const params = new URLSearchParams();
  const trimmedSearch = typeof search === "string" ? search.trim() : "";
  if (trimmedSearch) {
    params.set("search", trimmedSearch);
  }
  if (status && status !== "all") {
    params.set("status", status);
  }
  const query = params.toString();
  const path = query ? `/api/v1/lots?${query}` : "/api/v1/lots";
  return apiRequest(path, { method: "GET" });
}

export function createLot({ sku, quantity, expires_at }) {
  return apiRequest("/api/v1/lots", {
    method: "POST",
    body: JSON.stringify({
      sku,
      quantity,
      expires_at,
    }),
  });
}

export function fetchProductOptions() {
  return apiRequest("/api/v1/products", { method: "GET" });
}

function toFriendlyProbeErrorMessage(error) {
  if (error && typeof error.status === "number" && typeof error.message === "string" && error.message.trim() !== "") {
    return error.message.trim();
  }
  if (error && typeof error.message === "string") {
    const trimmed = error.message.trim();
    if (trimmed !== "" && VIETNAMESE_CHAR_PATTERN.test(trimmed)) {
      return trimmed;
    }
  }
  return "Không thể kết nối tới máy chủ Backend. Vui lòng kiểm tra dịch vụ đang chạy và bấm thử lại.";
}

function isHealthyProbeResult(result) {
  return Boolean(
    result !== null &&
      typeof result === "object" &&
      !Array.isArray(result) &&
      result.success === true &&
      result.data !== null &&
      typeof result.data === "object" &&
      !Array.isArray(result.data) &&
      result.data.status === "healthy"
  );
}

export function createHealthController(probeFn = fetchHealthLive, onStateChange = null) {
  let state = {
    status: "loading",
    uiState: "loading",
    message: "Đang kiểm tra kết nối tới máy chủ Backend...",
    apiBaseUrl: getApiBaseUrl(),
  };

  function commitState(patch) {
    state = {
      ...state,
      apiBaseUrl: getApiBaseUrl(),
      ...patch,
    };
    const snapshot = { ...state };
    if (typeof onStateChange === "function") {
      onStateChange(snapshot);
    }
    return snapshot;
  }

  function getState() {
    return { ...state };
  }

  async function checkHealth() {
    commitState({
      status: "loading",
      uiState: "loading",
      message: "Đang kiểm tra kết nối tới máy chủ Backend...",
    });

    try {
      const result = await probeFn();
      if (!isHealthyProbeResult(result)) {
        const customMessage =
          result !== null &&
          typeof result === "object" &&
          typeof result.message === "string" &&
          result.message.trim() !== ""
            ? result.message.trim()
            : "";
        const errorMessage = customMessage
          ? `${customMessage} Vui lòng kiểm tra cấu hình VITE_API_BASE_URL và thử lại.`
          : "Phản hồi từ máy chủ không khớp chuẩn sức khỏe hệ thống. Vui lòng kiểm tra cấu hình VITE_API_BASE_URL và thử lại.";
        return commitState({
          status: "error",
          uiState: "error",
          message: errorMessage,
        });
      }

      return commitState({
        status: "healthy",
        uiState: "empty",
        message: "Đã kết nối thông suốt với máy chủ Backend. Hệ thống sẵn sàng cho các buổi thực hành tiếp theo.",
      });
    } catch (error) {
      return commitState({
        status: "error",
        uiState: "error",
        message: toFriendlyProbeErrorMessage(error),
      });
    }
  }

  return {
    getState,
    checkHealth,
  };
}
