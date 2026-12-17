<script setup>
import { ref } from "vue";
import { exportNearExpiryCsv, exportStockCsv } from "../api/client.js";

const props = defineProps({
  serverToday: {
    type: String,
    default: "",
  },
});

const downloading = ref("");
const errorMessage = ref("");

async function handleExport(kind) {
  downloading.value = kind;
  errorMessage.value = "";
  try {
    if (kind === "stock") {
      await exportStockCsv(props.serverToday);
    } else {
      await exportNearExpiryCsv(props.serverToday);
    }
  } catch (error) {
    errorMessage.value =
      error?.message || "Không thể xuất tệp CSV. Vui lòng thử lại sau.";
  } finally {
    downloading.value = "";
  }
}
</script>

<template>
  <section
    data-testid="csv-export-card"
    class="rounded-2xl border border-[#dce7e0] bg-white p-5 shadow-sm sm:p-6"
  >
    <div class="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
      <div class="space-y-1">
        <p class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-[11px] font-semibold uppercase tracking-wider text-[#204835]">
          Xuất báo cáo kho
        </p>
        <h2 class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-lg font-semibold text-[#17261e]">
          Tải danh sách tồn kho &amp; lô cận date (CSV)
        </h2>
        <p class="text-xs text-[#476053]">
          Mở bằng Google Sheets (Tệp → Nhập) hoặc Excel. Lô cận date gồm các lô còn hàng hết hạn
          trong 7 ngày tới và lô đã quá hạn, xếp hạn sớm nhất lên trên.
        </p>
      </div>

      <div class="flex flex-col gap-2 sm:flex-row">
        <button
          type="button"
          data-testid="export-stock-csv"
          :disabled="downloading !== ''"
          class="inline-flex items-center justify-center rounded-lg border border-[#204835] bg-white px-4 py-2.5 text-sm font-semibold text-[#204835] shadow-sm transition hover:bg-[#eef4f0] disabled:cursor-not-allowed disabled:opacity-50"
          @click="handleExport('stock')"
        >
          {{ downloading === "stock" ? "Đang xuất..." : "Xuất tồn kho theo SKU" }}
        </button>
        <button
          type="button"
          data-testid="export-near-expiry-csv"
          :disabled="downloading !== ''"
          class="inline-flex items-center justify-center rounded-lg bg-[#204835] px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#19392a] disabled:cursor-not-allowed disabled:opacity-50"
          @click="handleExport('near-expiry')"
        >
          {{ downloading === "near-expiry" ? "Đang xuất..." : "Xuất lô cận date" }}
        </button>
      </div>
    </div>

    <p
      v-if="errorMessage"
      role="alert"
      data-testid="csv-export-error"
      class="mt-4 rounded-xl border border-[#ffdad6] bg-[#fff5f4] px-4 py-3 text-sm font-medium text-[#93000a]"
    >
      {{ errorMessage }}
    </p>
  </section>
</template>
