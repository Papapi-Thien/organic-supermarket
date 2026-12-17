<script setup>
import { onBeforeUnmount, onMounted, ref } from "vue";

const props = defineProps({
  title: { type: String, required: true },
  busy: { type: Boolean, default: false },
});

const emit = defineEmits(["close"]);

const panelRef = ref(null);
let previouslyFocused = null;

function onKeydown(event) {
  if (event.key === "Escape" && !props.busy) {
    emit("close");
  }
}

onMounted(() => {
  previouslyFocused = document.activeElement;
  document.addEventListener("keydown", onKeydown);
  const firstInput = panelRef.value?.querySelector("input, button");
  firstInput?.focus();
});

onBeforeUnmount(() => {
  document.removeEventListener("keydown", onKeydown);
  if (previouslyFocused && typeof previouslyFocused.focus === "function") {
    previouslyFocused.focus();
  }
});
</script>

<template>
  <div class="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/40 px-4 pt-16 pb-8">
    <div
      ref="panelRef"
      role="dialog"
      aria-modal="true"
      :aria-label="title"
      class="w-full max-w-md rounded-2xl bg-white p-6 text-[#17261e] shadow-xl"
    >
      <h2 class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-lg font-semibold">
        {{ title }}
      </h2>
      <slot />
    </div>
  </div>
</template>
