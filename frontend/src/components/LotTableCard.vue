<script setup>
import { computed } from "vue";
import {
  formatDateVi,
  formatDaysRemaining,
  getExpiryPresentation,
} from "../utils/lotExpiry.js";

const props = defineProps({
  items: {
    type: Array,
    default: () => [],
  },
  counts: {
    type: Object,
    default: () => ({
      all: 0,
      urgent: 0,
      warning: 0,
      safe: 0,
      depleted: 0,
    }),
  },
  loading: {
    type: Boolean,
    default: false,
  },
  errorMessage: {
    type: String,
    default: "",
  },
  searchQuery: {
    type: String,
    default: "",
  },
  activeFilter: {
    type: String,
    default: "all",
  },
});

const emit = defineEmits([
  "update:searchQuery",
  "update:activeFilter",
  "retry",
  "reset-filters",
]);

const filterOptions = computed(() => {
  const base = [
    { key: "all", label: "Tất cả", count: props.counts.all ?? 0 },
    { key: "urgent", label: "≤ 3 ngày", count: props.counts.urgent ?? 0 },
    { key: "warning", label: "4–7 ngày", count: props.counts.warning ?? 0 },
    { key: "safe", label: "> 7 ngày", count: props.counts.safe ?? 0 },
  ];
  if ((props.counts.depleted ?? 0) > 0 || props.activeFilter === "depleted") {
    base.push({
      key: "depleted",
      label: "Hết hàng",
      count: props.counts.depleted ?? 0,
    });
  }
  return base;
});

const hasActiveFilterOrSearch = computed(
  () => props.activeFilter !== "all" || props.searchQuery.trim() !== ""
);

function onSearchInput(event) {
  emit("update:searchQuery", event.target.value);
}

function selectFilter(filterKey) {
  emit("update:activeFilter", filterKey);
}
</script>

<template>
  <section
    data-testid="lot-table-card"
    class="overflow-hidden rounded-2xl border border-[#dce7e0] bg-white shadow-sm"
  >
    <div class="flex flex-col gap-4 bg-white p-6">
      <div class="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
        <div class="flex items-center gap-2.5">
          <h2 class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-lg font-semibold text-[#17261e]">
            Danh sách lô hàng
          </h2>
          <span
            data-testid="lot-total-badge"
            class="rounded-full bg-[#e8f0eb] px-3 py-1 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-xs font-semibold tabular-nums text-[#204835]"
          >
            {{ counts.all ?? 0 }} lô
          </span>
        </div>

        <div class="flex flex-col items-stretch gap-3 sm:flex-row sm:items-center">
          <div class="relative min-w-0 sm:w-64">
            <svg
              class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6b8275]"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
              aria-hidden="true"
            >
              <circle cx="11" cy="11" r="8" />
              <path d="m21 21-4.3-4.3" />
            </svg>
            <input
              :value="searchQuery"
              data-testid="lot-search-input"
              type="text"
              placeholder="Tìm theo SKU, mã lô hoặc tên..."
              class="h-10 w-full rounded-full border border-[#dce7e0] bg-[#f3f7f4] pl-9 pr-4 text-xs text-[#17261e] placeholder:text-[#6b8275] transition focus:border-[#204835]/60 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#204835]/15"
              @input="onSearchInput"
            />
          </div>

          <div
            data-testid="lot-filter-pills"
            class="flex flex-wrap items-center gap-1.5"
          >
            <button
              v-for="option in filterOptions"
              :key="option.key"
              type="button"
              :data-testid="`lot-filter-${option.key}`"
              :class="[
                'rounded-full px-3.5 py-1.5 font-[\'Plus_Jakarta_Sans\',system-ui,sans-serif] text-xs font-semibold transition',
                activeFilter === option.key
                  ? 'bg-[#204835] text-white shadow-sm'
                  : 'bg-[#e8f0eb] text-[#355042] hover:bg-[#dce7e0]',
              ]"
              @click="selectFilter(option.key)"
            >
              {{ option.label }} (<span class="tabular-nums">{{ option.count }}</span>)
            </button>
          </div>
        </div>
      </div>

      <div
        class="flex flex-wrap items-center gap-x-6 gap-y-2 rounded-xl border border-[#e4ede7] bg-[#f3f7f4] px-4 py-2.5 text-xs text-[#17261e]"
      >
        <div class="flex items-center gap-2">
          <span class="inline-block h-4 w-4 rounded border-l-4 border-[#ba1a1a] bg-[#ffdad6]" />
          <span>Đã quá hạn (gỡ khỏi kệ)</span>
        </div>
        <div class="flex items-center gap-2">
          <span class="inline-block h-4 w-4 rounded border-l-4 border-[#ea580c] bg-[#ffedd5]" />
          <span>Còn 0–3 ngày (Khẩn cấp)</span>
        </div>
        <div class="flex items-center gap-2">
          <span class="inline-block h-4 w-4 rounded border-l-4 border-[#eab308] bg-[#fef9c3]" />
          <span>Còn 4–7 ngày (Sắp hết hạn)</span>
        </div>
        <div class="flex items-center gap-2">
          <span class="inline-block h-4 w-4 rounded border-l-4 border-[#3d7a5c] bg-[#dcefe4]" />
          <span>Còn &gt; 7 ngày (An toàn)</span>
        </div>
        <div
          v-if="(counts.depleted ?? 0) > 0"
          class="flex items-center gap-2"
        >
          <span class="inline-block h-4 w-4 rounded border-l-4 border-[#6b8275]/50 bg-[#dce7e0]" />
          <span>Tồn bằng 0 (Đã hết hàng)</span>
        </div>
      </div>
    </div>

    <div
      v-if="loading"
      data-testid="lot-table-loading"
      aria-live="polite"
      class="border-t border-[#e4ede7] px-6 py-14 text-center"
    >
      <div class="mx-auto mb-3 h-7 w-7 animate-spin rounded-full border-2 border-[#204835]/25 border-t-[#204835]" />
      <p class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-sm font-semibold text-[#17261e]">
        Đang tải danh sách lô hàng...
      </p>
      <p class="mt-1 text-xs text-[#476053]">
        Hệ thống đang tổng hợp tồn kho theo hạn sử dụng sớm nhất.
      </p>
    </div>

    <div
      v-else-if="errorMessage"
      role="alert"
      data-testid="lot-table-error"
      class="border-t border-[#e4ede7] px-6 py-12 text-center"
    >
      <div class="mx-auto max-w-md rounded-xl border border-[#ba1a1a]/25 bg-[#ffdad6]/70 p-5">
        <p class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-sm font-semibold text-[#93000a]">
          Không thể tải danh sách lô hàng
        </p>
        <p class="mt-1.5 text-sm text-[#93000a]/90">
          {{ errorMessage }}
        </p>
        <button
          type="button"
          data-testid="lot-retry-button"
          class="mt-4 inline-flex items-center justify-center rounded-lg bg-[#204835] px-4 py-2 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-xs font-semibold text-white shadow-sm transition hover:bg-[#183728]"
          @click="emit('retry')"
        >
          Thử lại
        </button>
      </div>
    </div>

    <div
      v-else-if="items.length === 0"
      data-testid="lot-table-empty"
      class="border-t border-[#e4ede7] px-6 py-14 text-center"
    >
      <p class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-sm font-semibold text-[#17261e]">
        {{
          hasActiveFilterOrSearch
            ? "Không tìm thấy lô hàng phù hợp"
            : "Chưa có lô hàng nào trong kho"
        }}
      </p>
      <p class="mt-1 text-xs text-[#476053]">
        {{
          hasActiveFilterOrSearch
            ? "Hãy thử đổi từ khóa tìm kiếm hoặc chọn lại bộ lọc Tất cả."
            : "Hãy nhập lô hàng đầu tiên ở biểu mẫu phía trên."
        }}
      </p>
      <button
        v-if="hasActiveFilterOrSearch"
        type="button"
        class="mt-4 inline-flex items-center justify-center rounded-lg bg-[#e8f0eb] px-4 py-2 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-xs font-semibold text-[#17261e] transition hover:bg-[#dce7e0]"
        @click="emit('reset-filters')"
      >
        Xóa bộ lọc
      </button>
    </div>

    <div
      v-else
      class="max-h-[640px] overflow-auto border-t border-[#e4ede7]"
    >
      <table
        data-testid="lot-table"
        class="w-full border-collapse text-left"
      >
        <thead class="sticky top-0 z-10 bg-[#e8f0eb] text-[#2c4438] shadow-[0_1px_0_0_rgba(200,216,206,0.95)]">
          <tr>
            <th class="px-6 py-3 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-[11px] font-semibold uppercase tracking-wider">
              SKU
            </th>
            <th class="px-4 py-3 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-[11px] font-semibold uppercase tracking-wider">
              Tên sản phẩm
            </th>
            <th class="px-4 py-3 text-right font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-[11px] font-semibold uppercase tracking-wider">
              Số lượng
            </th>
            <th class="px-4 py-3 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-[11px] font-semibold uppercase tracking-wider">
              Ngày hết hạn
            </th>
            <th class="px-4 py-3 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-[11px] font-semibold uppercase tracking-wider">
              Còn lại
            </th>
            <th class="px-6 py-3 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-[11px] font-semibold uppercase tracking-wider">
              Trạng thái
            </th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="lot in items"
            :key="lot.id"
            :data-expiry-status="lot.expiry_status"
            :data-sku="lot.sku"
            :class="['transition-colors', getExpiryPresentation(lot.expiry_status, lot.days_remaining).rowClass]"
          >
            <td
              :class="[
                'whitespace-nowrap px-6 py-3.5 align-middle',
                getExpiryPresentation(lot.expiry_status, lot.days_remaining).firstCellClass,
              ]"
            >
              <div
                :class="[
                  'font-[\'Plus_Jakarta_Sans\',system-ui,sans-serif] text-xs font-semibold',
                  getExpiryPresentation(lot.expiry_status, lot.days_remaining).skuClass,
                ]"
              >
                {{ lot.sku }}
              </div>
              <div
                :class="[
                  'mt-0.5 text-[11px] tabular-nums',
                  getExpiryPresentation(lot.expiry_status, lot.days_remaining).lotCodeClass,
                ]"
              >
                {{ lot.lot_code }}
              </div>
            </td>

            <td class="px-4 py-3.5 align-middle">
              <div
                :class="[
                  'text-sm',
                  getExpiryPresentation(lot.expiry_status, lot.days_remaining).nameClass,
                ]"
              >
                {{ lot.product_name || "Chưa cập nhật tên" }}
              </div>
              <div
                v-if="lot.unit"
                :class="[
                  'mt-0.5 text-xs',
                  getExpiryPresentation(lot.expiry_status, lot.days_remaining).metaClass,
                ]"
              >
                {{ lot.unit }}
              </div>
            </td>

            <td
              :class="[
                'whitespace-nowrap px-4 py-3.5 text-right text-sm tabular-nums align-middle',
                getExpiryPresentation(lot.expiry_status, lot.days_remaining).numberClass,
              ]"
            >
              {{ lot.quantity }}
            </td>

            <td
              :class="[
                'whitespace-nowrap px-4 py-3.5 text-sm tabular-nums align-middle',
                getExpiryPresentation(lot.expiry_status, lot.days_remaining).numberClass,
              ]"
            >
              {{ formatDateVi(lot.expires_at) }}
            </td>

            <td
              :class="[
                'whitespace-nowrap px-4 py-3.5 font-[\'Plus_Jakarta_Sans\',system-ui,sans-serif] text-xs tabular-nums align-middle',
                getExpiryPresentation(lot.expiry_status, lot.days_remaining).daysClass,
              ]"
            >
              {{ formatDaysRemaining(lot.days_remaining, lot.expiry_status) }}
            </td>

            <td class="whitespace-nowrap px-6 py-3.5 align-middle">
              <span
                :class="[
                  'inline-flex items-center rounded-full px-3 py-1 font-[\'Plus_Jakarta_Sans\',system-ui,sans-serif] text-[11px] font-semibold',
                  getExpiryPresentation(lot.expiry_status, lot.days_remaining).badgeClass,
                ]"
              >
                {{ getExpiryPresentation(lot.expiry_status, lot.days_remaining).badgeLabel }}
              </span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
