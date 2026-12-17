<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import {
  createLot,
  fetchLots,
  fetchProductOptions,
} from "../api/client.js";
import AppHeader from "../components/AppHeader.vue";
import CsvExportCard from "../components/CsvExportCard.vue";
import CsvImportCard from "../components/CsvImportCard.vue";
import LotFormCard from "../components/LotFormCard.vue";
import LotTableCard from "../components/LotTableCard.vue";
import { formatDateVi } from "../utils/lotExpiry.js";

const items = ref([]);
const counts = ref({
  all: 0,
  urgent: 0,
  warning: 0,
  safe: 0,
  depleted: 0,
});
const serverToday = ref("");
const productOptions = ref([]);

const loading = ref(true);
const errorMessage = ref("");
const searchQuery = ref("");
const activeFilter = ref("all");

const submitting = ref(false);
const formError = ref("");
const successMessage = ref("");

const formRef = ref(null);
let searchTimerId = null;

const formattedToday = computed(() => {
  if (!serverToday.value) {
    return "Đang đồng bộ...";
  }
  return formatDateVi(serverToday.value);
});

async function loadLots() {
  loading.value = true;
  errorMessage.value = "";
  try {
    const response = await fetchLots({
      search: searchQuery.value,
      status: activeFilter.value,
    });
    const payload = response?.data;
    if (!payload || !Array.isArray(payload.items)) {
      throw new Error("Phản hồi danh sách lô hàng từ máy chủ không đúng định dạng.");
    }
    serverToday.value = payload.today || "";
    counts.value = payload.counts || {
      all: payload.items.length,
      urgent: 0,
      warning: 0,
      safe: 0,
      depleted: 0,
    };
    items.value = payload.items;
  } catch (error) {
    errorMessage.value =
      error?.message || "Không thể tải danh sách lô hàng. Vui lòng thử lại sau.";
  } finally {
    loading.value = false;
  }
}

async function loadProductOptions() {
  try {
    const response = await fetchProductOptions();
    if (Array.isArray(response?.data)) {
      productOptions.value = response.data;
    }
  } catch {
    // Gợi ý SKU là tiện ích hỗ trợ, không chặn hiển thị bảng lô hàng khi lỗi tạm thời
  }
}

function handleSearchUpdate(nextQuery) {
  searchQuery.value = nextQuery;
  if (searchTimerId !== null) {
    window.clearTimeout(searchTimerId);
  }
  searchTimerId = window.setTimeout(() => {
    loadLots();
  }, 180);
}

function handleFilterUpdate(nextFilter) {
  activeFilter.value = nextFilter;
  loadLots();
}

function handleResetFilters() {
  searchQuery.value = "";
  activeFilter.value = "all";
  loadLots();
}

async function handleCreateLot(payload) {
  submitting.value = true;
  formError.value = "";
  successMessage.value = "";

  try {
    const response = await createLot(payload);
    const created = response?.data;
    formRef.value?.resetForm();

    if (created) {
      successMessage.value = `Đã thêm lô ${created.lot_code} (SKU: ${created.sku}, SL: ${created.quantity}, hạn: ${formatDateVi(created.expires_at)}).`;
    } else {
      successMessage.value = "Đã thêm lô hàng mới thành công.";
    }

    await loadLots();
  } catch (error) {
    formError.value =
      error?.message || "Không thể lưu lô hàng mới. Vui lòng kiểm tra lại dữ liệu.";
  } finally {
    submitting.value = false;
  }
}

async function handleCsvImported() {
  await Promise.allSettled([loadLots(), loadProductOptions()]);
}

onMounted(async () => {
  await Promise.allSettled([loadLots(), loadProductOptions()]);
});

onBeforeUnmount(() => {
  if (searchTimerId !== null) {
    window.clearTimeout(searchTimerId);
  }
});
</script>

<template>
  <div
    data-testid="lots-screen"
    class="flex min-h-screen flex-col bg-[#f3f7f4] font-['Inter',system-ui,sans-serif] text-[#17261e]"
  >
    <AppHeader />

    <main class="mx-auto w-full max-w-7xl flex-1 px-4 py-7 sm:px-6 lg:px-10">
      <div class="flex flex-col gap-7">
        <section class="flex flex-col justify-between gap-4 md:flex-row md:items-end">
          <div class="space-y-1">
            <p class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-[11px] font-semibold uppercase tracking-wider text-[#204835]">
              AUAU Food · Quản lý kho
            </p>
            <h1 class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-3xl font-semibold tracking-tight text-[#17261e]">
              Lô hàng
            </h1>
            <p class="text-sm text-[#476053]">
              Nhập thông tin lô hàng và theo dõi hạn sử dụng theo màu cảnh báo.
            </p>
          </div>

          <div
            data-testid="lot-today-chip"
            class="inline-flex items-center gap-2 self-start rounded-full border border-[#dce7e0] bg-white px-4 py-2 shadow-sm md:self-auto"
          >
            <svg
              class="h-4 w-4 text-[#204835]"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
              aria-hidden="true"
            >
              <rect width="18" height="18" x="3" y="4" rx="2" />
              <path d="M16 2v4" />
              <path d="M8 2v4" />
              <path d="M3 10h18" />
            </svg>
            <span class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-xs font-semibold tabular-nums text-[#17261e]">
              Hôm nay: {{ formattedToday }}
            </span>
          </div>
        </section>

        <div
          v-if="successMessage"
          role="status"
          data-testid="lot-success-banner"
          class="flex items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-900"
        >
          <span>{{ successMessage }}</span>
          <button
            type="button"
            class="text-xs font-semibold text-emerald-800 underline hover:text-emerald-950"
            @click="successMessage = ''"
          >
            Đóng
          </button>
        </div>

        <LotFormCard
          ref="formRef"
          :product-options="productOptions"
          :server-today="serverToday"
          :submitting="submitting"
          :server-error="formError"
          @submit-lot="handleCreateLot"
          @clear-error="formError = ''"
        />

        <CsvImportCard @imported="handleCsvImported" />

        <CsvExportCard :server-today="serverToday" />

        <LotTableCard
          :items="items"
          :counts="counts"
          :loading="loading"
          :error-message="errorMessage"
          :search-query="searchQuery"
          :active-filter="activeFilter"
          @update:search-query="handleSearchUpdate"
          @update:active-filter="handleFilterUpdate"
          @retry="loadLots"
          @reset-filters="handleResetFilters"
        />
      </div>
    </main>

    <footer class="mt-8 border-t border-[#dce7e0] bg-[#e8f0eb]/70 py-5 text-center text-xs text-[#476053]">
      AUAU Food · Authentic Australian wholefood · Quản lý vận hành kho
    </footer>
  </div>
</template>
