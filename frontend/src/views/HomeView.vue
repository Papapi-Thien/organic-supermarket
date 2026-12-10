<script setup>
import { computed, onMounted, ref } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { createHealthController } from "../api/client.js";
import StatusBadge from "../components/StatusBadge.vue";

const brandLogoUrl = "/auau-food-logo.png";

const route = useRoute();

const healthState = ref({
  status: "loading",
  uiState: "loading",
  message: "Đang kiểm tra kết nối tới máy chủ Backend...",
  apiBaseUrl: "",
});

const controller = createHealthController(undefined, (nextSnapshot) => {
  healthState.value = nextSnapshot;
});

healthState.value = controller.getState();

const status = computed(() => healthState.value.status);
const uiState = computed(() => healthState.value.uiState);
const statusMessage = computed(() => healthState.value.message);
const displayApiBaseUrl = computed(
  () => healthState.value.apiBaseUrl || "Chưa cấu hình VITE_API_BASE_URL"
);
const isSessionExpiredNotice = computed(() => route.query?.auth === "expired");

function checkHealth() {
  return controller.checkHealth();
}

const curriculumStages = [
  {
    step: "Phân hệ 1",
    title: "Danh mục sản phẩm và lô hàng (FEFO)",
    summary:
      "Theo dõi từng mặt hàng hữu cơ theo lô nhập và ưu tiên xuất bán lô có hạn dùng gần nhất trước.",
    to: "/lots",
  },
  {
    step: "Phân hệ 2",
    title: "Cảnh báo cận date và gửi email 07:00 sáng",
    summary:
      "Tự động tổng hợp các lô sắp hết hạn để chủ cửa hàng kịp xử lý vào đầu ca sáng.",
    to: null,
  },
  {
    step: "Phân hệ 3",
    title: "Bán hàng, đặt hàng và trừ kho theo lô",
    summary:
      "Tạo đơn nhanh tại quầy hoặc từ khách đặt, tự động trừ tồn kho chính xác trên từng lô còn hạn.",
    to: null,
  },
  {
    step: "Phân hệ 4",
    title: "Báo cáo doanh thu và nhập xuất CSV",
    summary:
      "Đối soát doanh thu theo ngày và đồng bộ bảng tồn kho với tệp CSV hoặc Google Sheets.",
    to: null,
  },
];

onMounted(() => {
  checkHealth();
});
</script>

<template>
  <div class="flex min-h-screen flex-col bg-[#f3f7f4] font-['Inter',system-ui,sans-serif] text-[#17261e]">
    <header class="sticky top-0 z-30 bg-[#204835] text-white shadow-sm">
      <div class="mx-auto flex h-16 max-w-5xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <RouterLink
          to="/"
          class="flex items-center gap-3"
        >
          <img
            :src="brandLogoUrl"
            alt="AUAU Food - Authentic Australian wholefood"
            class="h-10 w-auto object-contain"
          />
        </RouterLink>

        <nav class="flex items-center gap-2 text-sm">
          <RouterLink
            to="/"
            aria-current="page"
            class="rounded-full bg-white/15 px-3.5 py-1.5 font-['Plus_Jakarta_Sans',system-ui,sans-serif] font-semibold text-white"
          >
            Trang chủ
          </RouterLink>
          <RouterLink
            to="/lots"
            class="rounded-full px-3.5 py-1.5 font-['Plus_Jakarta_Sans',system-ui,sans-serif] font-semibold text-white/80 transition hover:bg-white/10 hover:text-white"
          >
            Lô hàng
          </RouterLink>
        </nav>
      </div>
    </header>

    <main
      data-testid="welcome-screen"
      :data-ui-state="uiState"
      class="flex-1 px-4 py-8 sm:px-6 lg:px-8"
    >
      <div class="mx-auto max-w-5xl space-y-6">
        <div
          v-if="isSessionExpiredNotice"
          role="status"
          class="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900"
        >
          Phiên đăng nhập trước đó đã hết hạn. Khi học tới phần tài khoản, bạn có thể đăng nhập lại tại màn hình đăng nhập.
        </div>

        <section class="overflow-hidden rounded-2xl border border-[#dce7e0] bg-white shadow-sm">
          <div class="flex flex-col items-start justify-between gap-4 bg-[#204835] px-6 py-6 text-white sm:flex-row sm:items-center sm:px-8">
            <img
              :src="brandLogoUrl"
              alt="Logo AUAU Food"
              data-testid="home-brand-logo"
              class="h-14 w-auto object-contain sm:h-16"
            />
            <div class="shrink-0">
              <StatusBadge :status="status" />
            </div>
          </div>

          <div class="p-6 sm:p-8">
            <div class="space-y-2">
              <p class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-xs font-semibold uppercase tracking-wider text-[#204835]">
                AUAU Food · Hệ thống quản lý 3 tầng cho cửa hàng thực phẩm hữu cơ
              </p>
              <h1
                data-testid="app-title"
                class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-2xl font-bold tracking-tight text-[#17261e] sm:text-3xl"
              >
                Quản lý Cửa hàng Thực phẩm Hữu cơ AUAU Food
              </h1>
              <p class="max-w-2xl text-sm leading-relaxed text-[#476053]">
                Theo dõi kết nối hệ thống và truy cập nhanh các phân hệ quản lý lô hàng, cảnh báo cận date và vận hành cửa hàng.
              </p>
            </div>

            <div class="mt-6 flex flex-col gap-4 rounded-xl border border-[#dce7e0] bg-[#f3f7f4] p-4 sm:flex-row sm:items-center sm:justify-between">
              <div class="space-y-1">
                <div class="text-xs font-medium text-[#476053]">
                  Địa chỉ máy chủ API đang kết nối
                </div>
                <code
                  data-testid="api-base-url"
                  class="block break-all text-sm font-semibold text-[#17261e]"
                >
                  {{ displayApiBaseUrl }}
                </code>
                <p
                  data-testid="health-status-message"
                  class="pt-1 text-sm text-[#355042]"
                >
                  {{ statusMessage }}
                </p>
              </div>

              <div class="flex shrink-0 flex-wrap items-center gap-2">
                <RouterLink
                  to="/lots"
                  data-testid="open-lots-link"
                  class="inline-flex items-center justify-center rounded-lg bg-[#204835] px-4 py-2.5 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-sm font-semibold text-white shadow-sm transition hover:bg-[#183728] focus:outline-none focus:ring-2 focus:ring-[#204835] focus:ring-offset-2"
                >
                  Mở màn hình Lô hàng
                </RouterLink>
                <button
                  type="button"
                  data-testid="health-retry-button"
                  :disabled="status === 'loading'"
                  class="inline-flex items-center justify-center rounded-lg border border-[#204835]/30 bg-white px-4 py-2.5 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-sm font-semibold text-[#204835] shadow-sm transition hover:bg-[#e8f0eb] focus:outline-none focus:ring-2 focus:ring-[#204835] focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
                  @click="checkHealth"
                >
                  Kiểm tra lại kết nối
                </button>
              </div>
            </div>
          </div>
        </section>

        <section
          v-if="uiState === 'loading'"
          aria-live="polite"
          class="rounded-2xl border border-[#dce7e0] bg-white p-8 text-center shadow-sm"
        >
          <p class="text-base font-medium text-[#17261e]">
            Hệ thống đang kiểm tra phản hồi từ máy chủ Backend...
          </p>
          <p class="mt-1 text-sm text-[#476053]">
            Quá trình này thường chỉ mất vài giây trong lần mở trang đầu tiên.
          </p>
        </section>

        <section
          v-else-if="uiState === 'error'"
          role="alert"
          class="rounded-2xl border border-rose-200 bg-rose-50 p-6 shadow-sm sm:p-8"
        >
          <h2 class="text-lg font-semibold text-rose-900">
            Chưa kết nối được tới máy chủ Backend
          </h2>
          <p class="mt-2 text-sm leading-relaxed text-rose-800">
            Hãy kiểm tra máy chủ FastAPI đã được bật chưa và biến môi trường
            <code class="rounded bg-rose-100 px-1.5 py-0.5 font-mono text-xs">VITE_API_BASE_URL</code>
            trong tệp <code class="rounded bg-rose-100 px-1.5 py-0.5 font-mono text-xs">frontend/.env.local</code>
            đã trỏ đúng địa chỉ máy chủ API chưa, sau đó bấm nút Kiểm tra lại kết nối ở trên.
          </p>
        </section>

        <section
          v-if="uiState === 'empty'"
          data-testid="curriculum-empty-state"
          class="rounded-2xl border border-[#dce7e0] bg-white p-6 shadow-sm sm:p-8"
        >
          <div class="space-y-2">
            <h2 class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-lg font-semibold text-[#17261e]">
              Lộ trình 4 phân hệ vận hành cửa hàng AUAU Food
            </h2>
            <p class="text-sm leading-relaxed text-[#476053]">
              Kết nối 3 tầng đã sẵn sàng. Phân hệ 1 (Quản lý Lô hàng và cảnh báo hạn sử dụng) đã mở sử dụng ngay; các phân hệ tiếp theo sẽ lần lượt được kích hoạt theo lộ trình trong tệp PRD.md:
            </p>
          </div>

          <div class="mt-6 grid gap-4 sm:grid-cols-2">
            <article
              v-for="stage in curriculumStages"
              :key="stage.step"
              class="flex flex-col justify-between rounded-xl border border-[#dce7e0] bg-[#f3f7f4]/80 p-4"
            >
              <div>
                <div class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-xs font-semibold uppercase tracking-wide text-[#204835]">
                  {{ stage.step }}
                </div>
                <h3 class="mt-1 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-sm font-semibold text-[#17261e]">
                  {{ stage.title }}
                </h3>
                <p class="mt-1.5 text-sm leading-relaxed text-[#476053]">
                  {{ stage.summary }}
                </p>
              </div>
              <div
                v-if="stage.to"
                class="mt-3"
              >
                <RouterLink
                  :to="stage.to"
                  class="inline-flex items-center gap-1 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-xs font-semibold text-[#204835] underline-offset-2 hover:underline"
                >
                  Truy cập ngay →
                </RouterLink>
              </div>
            </article>
          </div>
        </section>
      </div>
    </main>

    <footer class="mt-8 border-t border-[#dce7e0] bg-[#e8f0eb]/70 py-5 text-center text-xs text-[#476053]">
      AUAU Food · Authentic Australian wholefood
    </footer>
  </div>
</template>
