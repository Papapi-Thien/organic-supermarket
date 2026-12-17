<script setup>
defineProps({
  title: { type: String, required: true },
  subtitle: { type: String, default: "" },
});

const brandLogoUrl = "/auau-food-logo.png";
</script>

<template>
  <div class="flex min-h-screen flex-col bg-[#f3f7f4] font-['Inter',system-ui,sans-serif] text-[#17261e]">
    <header class="bg-[#204835] text-white shadow-sm">
      <div class="mx-auto flex h-16 max-w-7xl items-center px-4 sm:px-6">
        <img
          :src="brandLogoUrl"
          alt="AUAU Food"
          class="h-10 w-auto object-contain"
        />
      </div>
    </header>

    <main class="flex-1 px-4 py-8 sm:py-12">
      <div class="mx-auto w-full max-w-md space-y-4">
        <div class="space-y-1 text-center">
          <h1 class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-2xl font-semibold tracking-tight">
            {{ title }}
          </h1>
          <p
            v-if="subtitle"
            class="text-sm text-[#476053]"
          >
            {{ subtitle }}
          </p>
        </div>
        <div class="space-y-4 rounded-2xl border border-[#dce7e0] bg-white p-6 shadow-sm">
          <slot />
        </div>
      </div>
    </main>
  </div>
</template>
