<script setup>
import { computed, ref } from "vue";

const props = defineProps({
  id: { type: String, required: true },
  label: { type: String, required: true },
  type: { type: String, default: "text" },
  modelValue: { type: String, default: "" },
  placeholder: { type: String, default: "" },
  hint: { type: String, default: "" },
  error: { type: String, default: "" },
  autocomplete: { type: String, default: "off" },
  disabled: { type: Boolean, default: false },
});

const emit = defineEmits(["update:modelValue"]);

const isPassword = props.type === "password";
const revealed = ref(false);
const inputType = computed(() => (isPassword && revealed.value ? "text" : props.type));
const borderClass = computed(() =>
  props.error ? "border-[#ba1a1a]" : "border-[#dce7e0] focus:border-[#204835]"
);
const inputRef = ref(null);

defineExpose({ focus: () => inputRef.value?.focus() });
</script>

<template>
  <div>
    <label
      :for="id"
      class="mb-1 block text-sm font-medium text-[#17261e]"
    >
      {{ label }}
    </label>
    <div class="relative">
      <input
        :id="id"
        ref="inputRef"
        :type="inputType"
        :value="modelValue"
        :placeholder="placeholder"
        :autocomplete="autocomplete"
        :disabled="disabled"
        :aria-invalid="error ? 'true' : 'false'"
        :aria-describedby="error ? `${id}-error` : hint ? `${id}-hint` : undefined"
        class="w-full rounded-lg border bg-white px-3 py-2.5 text-sm text-[#17261e] placeholder:text-[#6b8275] focus:outline-none focus:ring-2 focus:ring-[#204835]/20 disabled:cursor-not-allowed disabled:bg-[#f3f7f4]"
        :class="[borderClass, isPassword ? 'pr-16' : '']"
        @input="emit('update:modelValue', $event.target.value)"
      />
      <button
        v-if="isPassword"
        type="button"
        class="absolute right-2 top-1/2 -translate-y-1/2 rounded px-2 py-1 text-xs font-semibold text-[#476053] hover:bg-[#e8f0eb]"
        :aria-label="revealed ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'"
        :aria-pressed="revealed"
        @click="revealed = !revealed"
      >
        {{ revealed ? "Ẩn" : "Hiện" }}
      </button>
    </div>
    <p
      v-if="error"
      :id="`${id}-error`"
      class="mt-1 text-xs text-[#93000a]"
    >
      {{ error }}
    </p>
    <p
      v-else-if="hint"
      :id="`${id}-hint`"
      class="mt-1 text-xs text-[#6b8275]"
    >
      {{ hint }}
    </p>
  </div>
</template>
