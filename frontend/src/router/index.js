import { createRouter, createWebHistory } from "vue-router";
import { setUnauthorizedHandler } from "../api/client.js";
import HomeView from "../views/HomeView.vue";
import LotsView from "../views/LotsView.vue";

const routes = [
  {
    path: "/",
    name: "home",
    component: HomeView,
  },
  {
    path: "/lots",
    name: "lots",
    component: LotsView,
  },
];

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
});

// Nếu route đích (/login) đã được đăng ký thì chuyển thẳng tới đó,
// còn khi chưa dựng màn hình đăng nhập thì quay về trang chủ kèm cờ thông báo.
setUnauthorizedHandler(({ redirectTo }) => {
  const targetPath = redirectTo || "/login";
  const hasLoginRoute = router
    .getRoutes()
    .some((routeRecord) => routeRecord.path === targetPath);

  if (hasLoginRoute) {
    router.push(targetPath).catch(() => {});
    return;
  }

  router
    .push({
      name: "home",
      query: { auth: "expired" },
    })
    .catch(() => {});
});

export default router;
