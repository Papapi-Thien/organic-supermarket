import { createRouter, createWebHistory } from "vue-router";
import { setUnauthorizedHandler } from "../api/client.js";
import HomeView from "../views/HomeView.vue";

const routes = [
  {
    path: "/",
    name: "home",
    component: HomeView,
  },
];

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
});

// Ở khung khởi đầu Buổi 2 chưa có màn hình đăng nhập (/login sẽ mở từ Buổi 4).
// Nếu route đích đã được đăng ký thì chuyển thẳng tới đó, còn ở Buổi 2 thì
// quay về trang chủ kèm cờ thông báo để tránh lỗi 404 hoặc màn hình trắng.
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
