<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import AppHeader from "../components/AppHeader.vue";
import { fetchCatalog } from "../api/client.js";
import { authStore } from "../stores/auth.js";

const SEARCH_DEBOUNCE_MS = 250;

const search = ref("");
const category = ref("");
const categories = ref([]);
const items = ref([]);
const uiState = ref("loading");
const errorMessage = ref("");

let debounceTimer = null;
let requestSeq = 0;

const priceFormatter = new Intl.NumberFormat("vi-VN");

function formatPrice(value) {
  return `${priceFormatter.format(Number(value) || 0)}đ`;
}

const greeting = computed(() => {
  const name = authStore.state.user?.full_name;
  return name ? `Xin chào, ${name}` : "";
});

const hasFilter = computed(() => search.value.trim() !== "" || category.value !== "");

async function loadCatalog() {
  const seq = ++requestSeq;
  uiState.value = "loading";
  errorMessage.value = "";
  try {
    const response = await fetchCatalog({ search: search.value, category: category.value });
    if (seq !== requestSeq) {
      return;
    }
    const data = response?.data ?? {};
    items.value = Array.isArray(data.items) ? data.items : [];
    if (Array.isArray(data.categories) && data.categories.length > 0) {
      categories.value = data.categories;
    }
    uiState.value = items.value.length === 0 ? "empty" : "ready";
  } catch (error) {
    if (seq !== requestSeq) {
      return;
    }
    errorMessage.value =
      error?.message || "Không tải được danh sách sản phẩm. Vui lòng thử lại.";
    uiState.value = "error";
  }
}

function clearFilters() {
  search.value = "";
  category.value = "";
}

watch(search, () => {
  window.clearTimeout(debounceTimer);
  debounceTimer = window.setTimeout(loadCatalog, SEARCH_DEBOUNCE_MS);
});
watch(category, () => {
  window.clearTimeout(debounceTimer);
  loadCatalog();
});

onMounted(loadCatalog);
onBeforeUnmount(() => window.clearTimeout(debounceTimer));
</script>

<template>
  <div
    data-testid="catalog-screen"
    :data-ui-state="uiState"
    class="flex min-h-screen flex-col bg-[#f3f7f4] font-['Inter',system-ui,sans-serif] text-[#17261e]"
  >
    <AppHeader />

    <main class="mx-auto w-full max-w-7xl flex-1 px-4 py-7 sm:px-6">
      <div class="space-y-6">
        <section class="space-y-1">
          <p class="page-kicker">AUAU Food · Cửa hàng</p>
          <h1 class="page-title">Sản phẩm</h1>
          <p class="text-sm text-[#476053]">
            <span v-if="greeting">{{ greeting }}. </span>Thực phẩm hữu cơ của AUAU Food. Chức năng đặt hàng sẽ có ở bản cập nhật tới.
          </p>
        </section>

        <section class="flex flex-col gap-3 sm:flex-row sm:items-center">
          <label class="relative block flex-1">
            <span class="sr-only">Tìm sản phẩm</span>
            <input
              v-model="search"
              type="search"
              placeholder="Tìm theo tên sản phẩm, ví dụ: cải, táo, sữa hạt"
              class="w-full rounded-lg border border-[#dce7e0] bg-white px-3 py-2.5 text-sm placeholder:text-[#6b8275] focus:border-[#204835] focus:outline-none focus:ring-2 focus:ring-[#204835]/20"
            />
          </label>
          <label class="block sm:w-60">
            <span class="sr-only">Nhóm hàng</span>
            <select
              v-model="category"
              class="w-full rounded-lg border border-[#dce7e0] bg-white px-3 py-2.5 text-sm focus:border-[#204835] focus:outline-none focus:ring-2 focus:ring-[#204835]/20"
            >
              <option value="">Tất cả nhóm hàng</option>
              <option v-for="name in categories" :key="name" :value="name">{{ name }}</option>
            </select>
          </label>
        </section>

        <div
          v-if="uiState === 'loading'"
          class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4"
          data-testid="catalog-loading"
        >
          <div
            v-for="n in 8"
            :key="n"
            class="h-36 animate-pulse rounded-2xl border border-[#dce7e0] bg-white"
          ></div>
        </div>

        <div
          v-else-if="uiState === 'error'"
          class="rounded-2xl border border-[#ffdad6] bg-white p-8 text-center"
          data-testid="catalog-error"
        >
          <p class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] font-semibold text-[#93000a]">
            Không tải được danh sách
          </p>
          <p class="mt-1 text-sm text-[#476053]">{{ errorMessage }}</p>
          <button type="button" class="btn-secondary mt-4" @click="loadCatalog">Thử lại</button>
        </div>

        <div
          v-else-if="uiState === 'empty'"
          class="rounded-2xl border border-dashed border-[#dce7e0] bg-white p-10 text-center"
          data-testid="catalog-empty"
        >
          <p class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] font-semibold">
            {{ hasFilter ? "Không có sản phẩm phù hợp" : "Chưa có sản phẩm nào" }}
          </p>
          <p class="mt-1 text-sm text-[#476053]">
            {{ hasFilter ? "Thử từ khóa khác hoặc bỏ bộ lọc nhóm hàng." : "Cửa hàng sẽ sớm cập nhật sản phẩm." }}
          </p>
          <button v-if="hasFilter" type="button" class="btn-secondary mt-4" @click="clearFilters">
            Xóa bộ lọc
          </button>
        </div>

        <section
          v-else
          class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4"
          data-testid="catalog-grid"
        >
          <article
            v-for="item in items"
            :key="item.sku"
            data-testid="catalog-card"
            class="flex flex-col justify-between rounded-2xl border border-[#dce7e0] bg-white p-5 shadow-sm"
            :class="item.in_stock ? '' : 'opacity-70'"
          >
            <div class="space-y-2">
              <span
                class="inline-block rounded-full bg-[#e8f0eb] px-2.5 py-1 text-xs font-semibold text-[#204835]"
              >
                {{ item.category }}
              </span>
              <h2
                class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-base font-semibold leading-snug"
              >
                {{ item.name }}
              </h2>
              <p class="text-sm text-[#476053]">{{ item.unit }}</p>
            </div>
            <div class="mt-4 flex items-end justify-between gap-2">
              <p
                class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-xl font-semibold tabular-nums"
              >
                {{ formatPrice(item.price) }}
              </p>
              <span
                class="rounded-full px-2.5 py-1 text-xs font-semibold"
                :class="
                  item.in_stock
                    ? 'bg-emerald-100 text-emerald-900'
                    : 'bg-[#e4ede7] text-[#476053]'
                "
              >
                {{ item.in_stock ? "Còn hàng" : "Hết hàng" }}
              </span>
            </div>
          </article>
        </section>
      </div>
    </main>
  </div>
</template>
