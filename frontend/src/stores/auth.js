import { computed, reactive } from "vue";
import {
  clearAuthSession,
  fetchMe,
  getAuthToken,
  login as loginRequest,
  logout as logoutRequest,
  setAuthToken,
} from "../api/client.js";

export const ROLE_LABELS = {
  owner: "Chủ cửa hàng",
  staff: "Nhân viên",
  customer: "Khách hàng",
};

const state = reactive({
  user: null,
  loading: false,
  restored: false,
  // Đặt khi tải lại trang mà phiên cũ đã hết hạn, để trang đăng nhập báo cho người dùng biết
  expiredOnRestore: false,
});

let restorePromise = null;

export function defaultRouteForRole(role) {
  if (role === "owner") {
    return "/";
  }
  if (role === "staff") {
    return "/lots";
  }
  if (role === "customer") {
    return "/catalog";
  }
  return "/login";
}

const role = computed(() => state.user?.role ?? null);
const isLoggedIn = computed(() => state.user !== null);

function hasRole(...roles) {
  const allowed = roles.flat();
  return role.value !== null && allowed.includes(role.value);
}

function clearUser() {
  state.user = null;
}

async function doRestore() {
  if (!getAuthToken()) {
    clearUser();
    state.restored = true;
    return;
  }
  state.loading = true;
  try {
    const response = await fetchMe({ skipAuthRedirect: true });
    state.user = response?.data ?? null;
  } catch (error) {
    clearUser();
    if (error?.status === 401) {
      clearAuthSession();
      state.expiredOnRestore = true;
    }
    // Lỗi mạng hoặc máy chủ: giữ nguyên token để thử lại ở lần tải sau
  } finally {
    state.loading = false;
    state.restored = true;
  }
}

// Gọi nhiều lần vẫn chỉ gửi một yêu cầu /auth/me
function restore() {
  if (state.restored) {
    return Promise.resolve();
  }
  if (!restorePromise) {
    restorePromise = doRestore();
  }
  return restorePromise;
}

async function login({ email, password }) {
  state.loading = true;
  try {
    const response = await loginRequest({ email, password });
    const data = response?.data;
    if (!data?.access_token || !data?.user) {
      throw new Error("Phản hồi đăng nhập từ máy chủ không đúng định dạng.");
    }
    setAuthToken(data.access_token);
    state.user = data.user;
    state.restored = true;
    state.expiredOnRestore = false;
    return data.user;
  } finally {
    state.loading = false;
  }
}

async function logout() {
  try {
    if (getAuthToken()) {
      await logoutRequest();
    }
  } catch {
    // Mất mạng hoặc phiên đã hết hạn: vẫn xóa phiên trên máy này
  }
  clearAuthSession();
  clearUser();
  state.restored = true;
}

// Dùng khi máy chủ báo 401 giữa chừng (client.js đã xóa token)
function markSessionEnded() {
  clearUser();
  state.restored = true;
}

function consumeExpiredOnRestore() {
  const value = state.expiredOnRestore;
  state.expiredOnRestore = false;
  return value;
}

export const authStore = {
  state,
  role,
  isLoggedIn,
  hasRole,
  restore,
  login,
  logout,
  markSessionEnded,
  consumeExpiredOnRestore,
  defaultRouteForRole,
};

export function useAuth() {
  return authStore;
}

export default authStore;
