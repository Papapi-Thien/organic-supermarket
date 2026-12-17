import { createRouter, createWebHistory } from "vue-router";
import { AUTH_EXPIRED_REDIRECT_PATH, setUnauthorizedHandler } from "../api/client.js";
import { authStore } from "../stores/auth.js";
import ForgotPasswordView from "../views/ForgotPasswordView.vue";
import HomeView from "../views/HomeView.vue";
import LoginView from "../views/LoginView.vue";
import LotsView from "../views/LotsView.vue";
import RegisterView from "../views/RegisterView.vue";
import ResetPasswordView from "../views/ResetPasswordView.vue";
import StaffView from "../views/StaffView.vue";
import CatalogView from "../views/CatalogView.vue";

const routes = [
  {
    path: "/",
    name: "home",
    component: HomeView,
    meta: { roles: ["owner"] },
  },
  {
    path: "/lots",
    name: "lots",
    component: LotsView,
    meta: { roles: ["owner", "staff"] },
  },
  {
    path: "/staff",
    name: "staff",
    component: StaffView,
    meta: { roles: ["owner"] },
  },
  {
    path: "/catalog",
    name: "catalog",
    component: CatalogView,
    meta: { roles: ["owner", "staff", "customer"] },
  },
  {
    path: "/welcome",
    redirect: "/catalog",
  },
  {
    path: "/login",
    name: "login",
    component: LoginView,
    meta: { public: true },
  },
  {
    path: "/register",
    name: "register",
    component: RegisterView,
    meta: { public: true },
  },
  {
    path: "/forgot-password",
    name: "forgot-password",
    component: ForgotPasswordView,
    meta: { public: true },
  },
  {
    path: "/reset-password",
    name: "reset-password",
    component: ResetPasswordView,
    meta: { public: true },
  },
  {
    // Đường dẫn lạ: route guard đưa về trang mặc định của vai trò (hoặc /login nếu chưa đăng nhập)
    path: "/:pathMatch(.*)*",
    name: "not-found",
    component: { render: () => null },
  },
];

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
});

router.beforeEach(async (to) => {
  await authStore.restore();

  if (to.name === "not-found") {
    return authStore.isLoggedIn.value
      ? authStore.defaultRouteForRole(authStore.role.value)
      : "/login";
  }

  const isPublic = to.meta?.public === true;

  if (!isPublic && !authStore.isLoggedIn.value) {
    const query = {};
    if (authStore.consumeExpiredOnRestore()) {
      query.reason = "expired";
    }
    if (to.fullPath !== "/") {
      query.redirect = to.fullPath;
    }
    return { path: "/login", query };
  }

  if (isPublic && authStore.isLoggedIn.value) {
    return authStore.defaultRouteForRole(authStore.role.value);
  }

  // Sai vai trò: giữ nguyên đường dẫn, App.vue hiện màn hình 403 thay cho nội dung trang.
  return true;
});

// Máy chủ báo 401 giữa chừng (hết 3 giờ không thao tác hoặc đủ 12 giờ):
// client.js đã xóa token, ở đây xóa thông tin người dùng và đưa về trang đăng nhập.
setUnauthorizedHandler(({ redirectTo }) => {
  authStore.markSessionEnded();

  const current = router.currentRoute.value;
  if (current.meta?.public) {
    return;
  }

  const query = { reason: "expired" };
  if (current.fullPath && current.fullPath !== "/") {
    query.redirect = current.fullPath;
  }
  router
    .push({ path: redirectTo || AUTH_EXPIRED_REDIRECT_PATH, query })
    .catch(() => {});
});

export default router;
