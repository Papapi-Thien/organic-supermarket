<script setup>
import { computed } from "vue";

const props = defineProps({
  kind: {
    type: String,
    default: "ok",
    validator: (value) => ["error", "warn", "ok"].includes(value),
  },
  dismissible: { type: Boolean, default: false },
});

const emit = defineEmits(["dismiss"]);

const kindClass = computed(
  () =>
    ({
      error: "border-[#ffdad6] bg-[#ffdad6]/60 text-[#93000a]",
      warn: "border-amber-200 bg-amber-50 text-amber-900",
      ok: "border-emerald-200 bg-emerald-50 text-emerald-900",
    })[props.kind]
);
</script>

<template>
  <div
    :role="kind === 'error' ? 'alert' : 'status'"
    class="flex items-start justify-between gap-3 rounded-xl border px-4 py-3 text-sm"
    :class="kindClass"
  >
    <span><slot /></span>
    <button
      v-if="dismissible"
      type="button"
      class="shrink-0 text-xs font-semibold underline"
      @click="emit('dismiss')"
    >
      Đóng
    </button>
  </div>
</template>
