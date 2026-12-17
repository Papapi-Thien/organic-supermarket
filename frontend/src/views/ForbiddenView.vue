<script setup>
import { computed } from "vue";
import { RouterLink } from "vue-router";
import AppHeader from "../components/AppHeader.vue";
import { authStore } from "../stores/auth.js";

const homePath = computed(() => authStore.defaultRouteForRole(authStore.role.value));
</script>

<template>
  <div
    data-testid="forbidden-screen"
    class="flex min-h-screen flex-col bg-[#f3f7f4] font-['Inter',system-ui,sans-serif] text-[#17261e]"
  >
    <AppHeader />

    <main class="mx-auto w-full max-w-7xl flex-1 px-4 py-7 sm:px-6">
      <section class="mx-auto max-w-lg rounded-2xl border border-[#dce7e0] bg-white p-10 text-center shadow-sm">
        <p class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-4xl font-semibold text-[#204835]">
          403
        </p>
        <h1 class="mt-2 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-xl font-semibold">
          Bạn không có quyền xem trang này
        </h1>
        <p class="mt-1 text-sm text-[#476053]">
          Trang này dành cho vai trò khác. Hãy quay về khu vực của bạn.
        </p>
        <RouterLink
          :to="homePath"
          data-testid="forbidden-home-link"
          class="btn-primary mt-5"
        >
          Về trang của tôi
        </RouterLink>
      </section>
    </main>
  </div>
</template>
