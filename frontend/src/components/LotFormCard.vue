<script setup>
import { computed, ref } from "vue";
import { formatDateVi } from "../utils/lotExpiry.js";

const MAX_QUANTITY = 100000;

const props = defineProps({
  productOptions: {
    type: Array,
    default: () => [],
  },
  serverToday: {
    type: String,
    default: "",
  },
  submitting: {
    type: Boolean,
    default: false,
  },
  serverError: {
    type: String,
    default: "",
  },
});

const emit = defineEmits(["submit-lot", "clear-error"]);

const sku = ref("");
const quantity = ref("");
const expiresAt = ref("");
const localError = ref("");

const matchedProduct = computed(() => {
  const normalized = sku.value.trim().toUpperCase();
  if (!normalized) {
    return null;
  }
  return props.productOptions.find((item) => item.sku === normalized) || null;
});

const displayError = computed(() => localError.value || props.serverError);

function clearErrors() {
  localError.value = "";
  if (props.serverError) {
    emit("clear-error");
  }
}

function resetForm() {
  sku.value = "";
  quantity.value = "";
  expiresAt.value = "";
  clearErrors();
}

function handleSubmit() {
  clearErrors();

  const normalizedSku = sku.value.trim().toUpperCase();
  if (!normalizedSku) {
    localError.value = "Vui lòng nhập mã SKU.";
    return;
  }
  if (normalizedSku.length > 64) {
    localError.value = "Mã SKU không được vượt quá 64 ký tự.";
    return;
  }

  const rawQty = String(quantity.value ?? "").trim();
  if (!rawQty || !/^-?\d+$/.test(rawQty)) {
    localError.value = "Số lượng phải là số nguyên hợp lệ.";
    return;
  }
  const parsedQty = Number.parseInt(rawQty, 10);
  if (parsedQty <= 0) {
    localError.value = "Số lượng phải lớn hơn 0.";
    return;
  }
  if (parsedQty > MAX_QUANTITY) {
    localError.value = "Số lượng không được vượt quá 100.000.";
    return;
  }

  const trimmedDate = expiresAt.value.trim();
  if (!trimmedDate) {
    localError.value = "Vui lòng chọn ngày hết hạn.";
    return;
  }
  if (props.serverToday && trimmedDate < props.serverToday) {
    localError.value = `Ngày hết hạn không được trước hôm nay (${formatDateVi(props.serverToday)}).`;
    return;
  }

  emit("submit-lot", {
    sku: normalizedSku,
    quantity: parsedQty,
    expires_at: trimmedDate,
  });
}

defineExpose({
  resetForm,
});
</script>

<template>
  <section
    data-testid="lot-form-card"
    class="rounded-2xl border border-[#dce7e0] bg-white p-6 shadow-sm"
  >
    <div class="mb-4 flex items-center gap-2">
      <svg
        class="h-5 w-5 text-[#204835]"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
        aria-hidden="true"
      >
        <path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z" />
        <path d="m3.3 7 8.7 5 8.7-5" />
        <path d="M12 22V12" />
      </svg>
      <h2 class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-lg font-semibold text-[#17261e]">
        Nhập lô hàng mới
      </h2>
    </div>

    <form
      novalidate
      class="grid grid-cols-1 items-end gap-4 md:grid-cols-4"
      @submit.prevent="handleSubmit"
    >
      <div class="flex flex-col gap-1.5">
        <label
          for="lot-sku-input"
          class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-xs font-semibold tracking-wide text-[#17261e]"
        >
          SKU
        </label>
        <input
          id="lot-sku-input"
          v-model="sku"
          data-testid="lot-sku-input"
          type="text"
          list="lot-sku-suggestions"
          autocomplete="off"
          placeholder="VD: ORG-RAU-001"
          :disabled="submitting"
          class="h-11 w-full rounded-lg border border-[#dce7e0] bg-[#f3f7f4] px-4 text-sm text-[#17261e] placeholder:text-[#6b8275] transition focus:border-[#204835] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#204835]/20 disabled:cursor-not-allowed disabled:opacity-60"
          @input="clearErrors"
        />
        <datalist id="lot-sku-suggestions">
          <option
            v-for="item in productOptions"
            :key="item.sku"
            :value="item.sku"
          >
            {{ item.name }} ({{ item.unit }})
          </option>
        </datalist>
      </div>

      <div class="flex flex-col gap-1.5">
        <label
          for="lot-qty-input"
          class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-xs font-semibold tracking-wide text-[#17261e]"
        >
          Số lượng
        </label>
        <input
          id="lot-qty-input"
          v-model="quantity"
          data-testid="lot-quantity-input"
          type="number"
          min="1"
          :max="MAX_QUANTITY"
          step="1"
          placeholder="VD: 24"
          :disabled="submitting"
          class="h-11 w-full rounded-lg border border-[#dce7e0] bg-[#f3f7f4] px-4 text-sm tabular-nums text-[#17261e] placeholder:text-[#6b8275] transition focus:border-[#204835] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#204835]/20 disabled:cursor-not-allowed disabled:opacity-60"
          @input="clearErrors"
        />
      </div>

      <div class="flex flex-col gap-1.5">
        <label
          for="lot-expiry-input"
          class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-xs font-semibold tracking-wide text-[#17261e]"
        >
          Ngày hết hạn
        </label>
        <input
          id="lot-expiry-input"
          v-model="expiresAt"
          data-testid="lot-expires-input"
          type="date"
          :min="serverToday || undefined"
          :disabled="submitting"
          class="h-11 w-full rounded-lg border border-[#dce7e0] bg-[#f3f7f4] px-4 text-sm tabular-nums text-[#17261e] placeholder:text-[#6b8275] transition focus:border-[#204835] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#204835]/20 disabled:cursor-not-allowed disabled:opacity-60"
          @input="clearErrors"
        />
      </div>

      <div class="flex items-center gap-2">
        <button
          type="submit"
          data-testid="lot-submit-button"
          :disabled="submitting"
          class="inline-flex h-11 flex-1 items-center justify-center gap-1.5 rounded-lg bg-[#204835] px-4 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-sm font-semibold text-white shadow-sm transition hover:bg-[#183728] focus:outline-none focus:ring-2 focus:ring-[#204835] focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
        >
          <svg
            v-if="!submitting"
            class="h-4 w-4"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2.2"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <path d="M12 5v14" />
            <path d="M5 12h14" />
          </svg>
          <span>{{ submitting ? "Đang lưu..." : "Thêm lô hàng" }}</span>
        </button>

        <button
          type="button"
          data-testid="lot-reset-button"
          :disabled="submitting"
          class="h-11 rounded-lg bg-[#e8f0eb] px-4 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-sm font-semibold text-[#17261e] transition hover:bg-[#dce7e0] focus:outline-none focus:ring-2 focus:ring-[#204835]/30 disabled:cursor-not-allowed disabled:opacity-60"
          @click="resetForm"
        >
          Đặt lại
        </button>
      </div>
    </form>

    <div
      v-if="matchedProduct"
      class="mt-3 text-xs text-[#476053]"
    >
      Sản phẩm khớp mã SKU:
      <span class="font-semibold text-[#17261e]">{{ matchedProduct.name }}</span>
      ({{ matchedProduct.unit }})
    </div>

    <div
      v-if="displayError"
      role="alert"
      data-testid="lot-form-error"
      class="mt-4 rounded-xl border border-[#ba1a1a]/30 bg-[#ffdad6] px-4 py-3 text-sm font-medium text-[#93000a]"
    >
      {{ displayError }}
    </div>
  </section>
</template>
