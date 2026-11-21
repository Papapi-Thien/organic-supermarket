<script setup>
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { createHealthController } from "../api/client.js";
import StatusBadge from "../components/StatusBadge.vue";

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
  },
  {
    step: "Phân hệ 2",
    title: "Cảnh báo cận date và gửi email 07:00 sáng",
    summary:
      "Tự động tổng hợp các lô sắp hết hạn để chủ cửa hàng kịp xử lý vào đầu ca sáng.",
  },
  {
    step: "Phân hệ 3",
    title: "Bán hàng, đặt hàng và trừ kho theo lô",
    summary:
      "Tạo đơn nhanh tại quầy hoặc từ khách đặt, tự động trừ tồn kho chính xác trên từng lô còn hạn.",
  },
  {
    step: "Phân hệ 4",
    title: "Báo cáo doanh thu và nhập xuất CSV",
    summary:
      "Đối soát doanh thu theo ngày và đồng bộ bảng tồn kho với tệp CSV hoặc Google Sheets.",
  },
];

onMounted(() => {
  checkHealth();
});
</script>

<template>
  <main
    data-testid="welcome-screen"
    :data-ui-state="uiState"
    class="min-h-screen bg-stone-50 px-4 py-10 text-stone-900 sm:px-6 lg:px-8"
  >
    <div class="mx-auto max-w-4xl space-y-6">
      <div
        v-if="isSessionExpiredNotice"
        role="status"
        class="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900"
      >
        Phiên đăng nhập trước đó đã hết hạn. Khi học tới phần tài khoản, bạn có thể đăng nhập lại tại màn hình đăng nhập.
      </div>

      <header class="rounded-2xl border border-stone-200 bg-white p-6 shadow-sm sm:p-8">
        <div class="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div class="space-y-2">
            <p class="text-xs font-semibold uppercase tracking-wider text-emerald-700">
              Khung khởi đầu 3 tầng cho cửa hàng thực phẩm hữu cơ
            </p>
            <h1
              data-testid="app-title"
              class="text-2xl font-bold tracking-tight text-stone-900 sm:text-3xl"
            >
              Quản lý Cửa hàng Thực phẩm Hữu cơ
            </h1>
            <p class="max-w-2xl text-sm leading-relaxed text-stone-600">
              Màn hình kiểm tra kết nối giữa giao diện Vue 3 và máy chủ FastAPI trước khi xây dựng các nghiệp vụ quản lý lô hàng và đơn bán.
            </p>
          </div>
          <div class="shrink-0">
            <StatusBadge :status="status" />
          </div>
        </div>

        <div class="mt-6 flex flex-col gap-4 rounded-xl border border-stone-200 bg-stone-50 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div class="space-y-1">
            <div class="text-xs font-medium text-stone-500">
              Địa chỉ máy chủ API đang kết nối
            </div>
            <code
              data-testid="api-base-url"
              class="block break-all text-sm font-semibold text-stone-800"
            >
              {{ displayApiBaseUrl }}
            </code>
            <p
              data-testid="health-status-message"
              class="pt-1 text-sm text-stone-700"
            >
              {{ statusMessage }}
            </p>
          </div>

          <div class="shrink-0">
            <button
              type="button"
              data-testid="health-retry-button"
              :disabled="status === 'loading'"
              class="inline-flex items-center justify-center rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-800 focus:outline-none focus:ring-2 focus:ring-emerald-600 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
              @click="checkHealth"
            >
              Kiểm tra lại kết nối
            </button>
          </div>
        </div>
      </header>

      <section
        v-if="uiState === 'loading'"
        aria-live="polite"
        class="rounded-2xl border border-stone-200 bg-white p-8 text-center shadow-sm"
      >
        <p class="text-base font-medium text-stone-800">
          Hệ thống đang kiểm tra phản hồi từ máy chủ Backend...
        </p>
        <p class="mt-1 text-sm text-stone-500">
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
        class="rounded-2xl border border-stone-200 bg-white p-6 shadow-sm sm:p-8"
      >
        <div class="space-y-2">
          <h2 class="text-lg font-semibold text-stone-900">
            Chưa có phân hệ nghiệp vụ nào được mở ở khung khởi đầu Buổi 2
          </h2>
          <p class="text-sm leading-relaxed text-stone-600">
            Kết nối 3 tầng đã sẵn sàng. Từ các buổi học tiếp theo, bạn sẽ lần lượt hoàn thiện 4 phân hệ thực tế của cửa hàng dựa trên bản đặc tả trong tệp PRD.md:
          </p>
        </div>

        <div class="mt-6 grid gap-4 sm:grid-cols-2">
          <article
            v-for="stage in curriculumStages"
            :key="stage.step"
            class="rounded-xl border border-stone-200 bg-stone-50/70 p-4"
          >
            <div class="text-xs font-semibold uppercase tracking-wide text-emerald-700">
              {{ stage.step }}
            </div>
            <h3 class="mt-1 text-sm font-semibold text-stone-900">
              {{ stage.title }}
            </h3>
            <p class="mt-1.5 text-sm leading-relaxed text-stone-600">
              {{ stage.summary }}
            </p>
          </article>
        </div>
      </section>
    </div>
  </main>
</template>
