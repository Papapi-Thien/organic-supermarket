<script setup>
import { ref } from "vue";
import { importInventoryCsv } from "../api/client.js";

const emit = defineEmits(["imported"]);

const fileInputRef = ref(null);
const selectedFile = ref(null);
const uploading = ref(false);
const errorMessage = ref("");
const rowErrors = ref([]);
const summary = ref(null);

function handleFileChange(event) {
  const files = event.target?.files;
  selectedFile.value = files && files.length > 0 ? files[0] : null;
  errorMessage.value = "";
  rowErrors.value = [];
  summary.value = null;
}

function clearSelection() {
  selectedFile.value = null;
  if (fileInputRef.value) {
    fileInputRef.value.value = "";
  }
}

async function handleUpload() {
  if (!selectedFile.value) {
    errorMessage.value = "Vui lòng chọn một tệp .csv trước khi nhập.";
    return;
  }

  uploading.value = true;
  errorMessage.value = "";
  rowErrors.value = [];
  summary.value = null;

  try {
    const response = await importInventoryCsv(selectedFile.value);
    summary.value = response?.data || null;
    clearSelection();
    emit("imported", summary.value);
  } catch (error) {
    errorMessage.value =
      error?.message || "Không thể nhập tệp CSV. Vui lòng kiểm tra lại dữ liệu.";
    const payloadErrors = error?.payload?.errors;
    if (Array.isArray(payloadErrors)) {
      rowErrors.value = payloadErrors;
    }
  } finally {
    uploading.value = false;
  }
}
</script>

<template>
  <section
    data-testid="csv-import-card"
    class="rounded-2xl border border-[#dce7e0] bg-white p-5 shadow-sm sm:p-6"
  >
    <div class="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
      <div class="space-y-1">
        <p class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-[11px] font-semibold uppercase tracking-wider text-[#204835]">
          Nhập hàng loạt
        </p>
        <h2 class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-lg font-semibold text-[#17261e]">
          Nhập nhanh danh mục &amp; lô hàng từ tệp CSV
        </h2>
        <p class="text-xs text-[#476053]">
          Hỗ trợ tệp xuất từ Google Sheets/Excel (UTF-8). Cột bắt buộc:
          <code class="rounded bg-[#eef4f0] px-1.5 py-0.5 text-[11px] text-[#17261e]">sku, name, category, unit, price</code>.
          Có thể kèm thêm cột lô hàng:
          <code class="rounded bg-[#eef4f0] px-1.5 py-0.5 text-[11px] text-[#17261e]">lot_code, quantity, received_at, expires_at</code>.
          Nếu có bất kỳ dòng lỗi nào, toàn bộ tệp sẽ được hủy lưu để đảm bảo dữ liệu sạch 100%.
        </p>
      </div>
    </div>

    <div class="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center">
      <input
        ref="fileInputRef"
        data-testid="csv-file-input"
        type="file"
        accept=".csv,text/csv"
        :disabled="uploading"
        class="block w-full flex-1 cursor-pointer rounded-lg border border-[#dce7e0] bg-[#f8fbf9] px-3 py-2 text-sm text-[#17261e] file:mr-3 file:cursor-pointer file:rounded-md file:border-0 file:bg-[#204835] file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-white hover:file:bg-[#19392a] disabled:cursor-not-allowed disabled:opacity-60"
        @change="handleFileChange"
      />
      <button
        type="button"
        data-testid="csv-import-submit"
        :disabled="uploading || !selectedFile"
        class="inline-flex items-center justify-center rounded-lg bg-[#204835] px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#19392a] disabled:cursor-not-allowed disabled:opacity-50"
        @click="handleUpload"
      >
        {{ uploading ? "Đang nhập CSV..." : "Nhập từ CSV" }}
      </button>
    </div>

    <div
      v-if="summary"
      role="status"
      data-testid="csv-import-success"
      class="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900"
    >
      <p class="font-semibold">Nhập dữ liệu CSV thành công ({{ summary.total_rows }} dòng):</p>
      <ul class="mt-1 list-disc space-y-0.5 pl-5 text-xs">
        <li>Sản phẩm (SKU): {{ summary.products_created }} tạo mới, {{ summary.products_updated }} cập nhật.</li>
        <li>Lô hàng: {{ summary.lots_created }} tạo mới, {{ summary.lots_skipped }} đã tồn tại (bỏ qua).</li>
      </ul>
    </div>

    <div
      v-if="errorMessage"
      role="alert"
      data-testid="csv-import-error"
      class="mt-4 rounded-xl border border-[#ffdad6] bg-[#fff5f4] px-4 py-3 text-sm text-[#93000a]"
    >
      <p class="font-semibold">{{ errorMessage }}</p>
      <ul
        v-if="rowErrors.length > 0"
        class="mt-2 max-h-48 list-disc space-y-1 overflow-y-auto pl-5 text-xs text-[#7a1b1b]"
      >
        <li v-for="(err, idx) in rowErrors" :key="`${err.row}-${idx}`">
          <span class="font-semibold">Dòng {{ err.row }}</span>
          <span v-if="err.sku"> ({{ err.sku }})</span>: {{ err.message }}
        </li>
      </ul>
    </div>
  </section>
</template>
