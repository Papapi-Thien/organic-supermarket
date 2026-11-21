<script setup>
import { computed } from "vue";

const props = defineProps({
  status: {
    type: String,
    default: "loading",
    validator: (value) => ["loading", "healthy", "error"].includes(value),
  },
});

const badgeAppearance = computed(() => {
  if (props.status === "healthy") {
    return {
      label: "Máy chủ hoạt động tốt",
      wrapperClass: "bg-emerald-50 text-emerald-800 ring-emerald-200",
      dotClass: "bg-emerald-600",
    };
  }
  if (props.status === "error") {
    return {
      label: "Chưa kết nối được máy chủ",
      wrapperClass: "bg-rose-50 text-rose-800 ring-rose-200",
      dotClass: "bg-rose-600",
    };
  }
  return {
    label: "Đang kiểm tra kết nối",
    wrapperClass: "bg-amber-50 text-amber-800 ring-amber-200",
    dotClass: "bg-amber-500 animate-pulse",
  };
});
</script>

<template>
  <span
    data-testid="health-status-badge"
    :data-status="status"
    class="inline-flex items-center gap-2 rounded-full px-3.5 py-1.5 text-sm font-medium ring-1 ring-inset transition-colors"
    :class="badgeAppearance.wrapperClass"
  >
    <span
      class="h-2.5 w-2.5 rounded-full"
      :class="badgeAppearance.dotClass"
      aria-hidden="true"
    />
    <span>{{ badgeAppearance.label }}</span>
  </span>
</template>
