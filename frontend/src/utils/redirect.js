// Chỉ cho phép đường dẫn nội bộ: bắt đầu bằng "/" và không phải "//" hay "/\"
export function safeRedirectPath(value) {
  const raw = Array.isArray(value) ? value[0] : value;
  if (typeof raw !== "string") {
    return "";
  }
  const path = raw.trim();
  if (!path.startsWith("/") || path.startsWith("//") || path.startsWith("/\\")) {
    return "";
  }
  if (/[\u0000-\u001f]/.test(path)) {
    return "";
  }
  return path;
}
