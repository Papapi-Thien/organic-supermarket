<script setup>
import { RouterView } from "vue-router";
import ForbiddenView from "./views/ForbiddenView.vue";
import { authStore } from "./stores/auth.js";

// Chỉ là tiện ích giao diện: việc chặn thật nằm ở máy chủ (401, 403).
function screenState(route) {
  if (route.meta?.public) {
    return "page";
  }
  if (!authStore.isLoggedIn.value) {
    return "blank";
  }
  const roles = route.meta?.roles;
  if (Array.isArray(roles) && !authStore.hasRole(roles)) {
    return "forbidden";
  }
  return "page";
}
</script>

<template>
  <RouterView v-slot="{ Component, route }">
    <template v-if="screenState(route) === 'forbidden'">
      <ForbiddenView />
    </template>
    <component
      :is="Component"
      v-else-if="screenState(route) === 'page'"
    />
  </RouterView>
</template>
