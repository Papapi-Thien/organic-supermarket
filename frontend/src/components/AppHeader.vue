<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { ROLE_LABELS, authStore } from "../stores/auth.js";
import AlertBanner from "./AlertBanner.vue";
import ChangePasswordModal from "./ChangePasswordModal.vue";

const brandLogoUrl = "/auau-food-logo.png";

const NAV_BY_ROLE = {
  owner: [
    { to: "/", label: "Tổng quan" },
    { to: "/lots", label: "Lô hàng" },
    { to: "/catalog", label: "Sản phẩm" },
    { to: "/staff", label: "Nhân viên" },
  ],
  staff: [
    { to: "/lots", label: "Lô hàng" },
    { to: "/catalog", label: "Sản phẩm" },
  ],
  customer: [{ to: "/catalog", label: "Sản phẩm" }],
};

const route = useRoute();
const router = useRouter();

const menuOpen = ref(false);
const passwordModalOpen = ref(false);
const loggingOut = ref(false);
const notice = ref("");
const menuRoot = ref(null);

const user = computed(() => authStore.state.user);
const navItems = computed(() => NAV_BY_ROLE[authStore.role.value] ?? []);
const roleLabel = computed(() => ROLE_LABELS[authStore.role.value] ?? "");
const homePath = computed(() => authStore.defaultRouteForRole(authStore.role.value));
const initials = computed(() => {
  const words = String(user.value?.full_name ?? "")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  const letters = words
    .slice(-2)
    .map((word) => word[0])
    .join("");
  return (letters || String(user.value?.email ?? "?")[0] || "?").toUpperCase();
});

function isActive(item) {
  return route.path === item.to;
}

function onDocumentClick(event) {
  if (menuOpen.value && menuRoot.value && !menuRoot.value.contains(event.target)) {
    menuOpen.value = false;
  }
}

function onDocumentKeydown(event) {
  if (event.key === "Escape") {
    menuOpen.value = false;
  }
}

function openPasswordModal() {
  menuOpen.value = false;
  passwordModalOpen.value = true;
}

function handlePasswordChanged() {
  passwordModalOpen.value = false;
  notice.value = "Đã đổi mật khẩu. Các thiết bị khác đã bị đăng xuất.";
}

async function handleLogout() {
  if (loggingOut.value) {
    return;
  }
  loggingOut.value = true;
  menuOpen.value = false;
  await authStore.logout();
  loggingOut.value = false;
  router.push("/login").catch(() => {});
}

watch(
  () => route.path,
  () => {
    notice.value = "";
    menuOpen.value = false;
  }
);

onMounted(() => {
  document.addEventListener("click", onDocumentClick);
  document.addEventListener("keydown", onDocumentKeydown);
});

onBeforeUnmount(() => {
  document.removeEventListener("click", onDocumentClick);
  document.removeEventListener("keydown", onDocumentKeydown);
});
</script>

<template>
  <header
    data-testid="app-header"
    class="relative z-30 bg-[#204835] text-white shadow-sm"
  >
    <div class="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-2 sm:px-6">
      <RouterLink
        :to="homePath"
        class="flex items-center gap-3"
      >
        <img
          :src="brandLogoUrl"
          alt="AUAU Food - Authentic Australian wholefood"
          class="h-10 w-auto object-contain"
        />
      </RouterLink>

      <nav
        aria-label="Điều hướng chính"
        class="order-3 flex w-full items-center gap-1 overflow-x-auto sm:order-none sm:w-auto"
      >
        <RouterLink
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          :aria-current="isActive(item) ? 'page' : undefined"
          class="shrink-0 whitespace-nowrap rounded-full px-3.5 py-1.5 font-['Plus_Jakarta_Sans',system-ui,sans-serif] text-sm font-semibold transition"
          :class="
            isActive(item)
              ? 'bg-white/15 text-white'
              : 'text-white/80 hover:bg-white/10 hover:text-white'
          "
        >
          {{ item.label }}
        </RouterLink>
      </nav>

      <div
        ref="menuRoot"
        class="relative"
      >
        <button
          type="button"
          data-testid="user-menu-button"
          class="flex items-center gap-2 rounded-full border border-white/25 bg-white/10 py-1 pl-1 pr-3 hover:bg-white/15"
          aria-label="Menu tài khoản"
          aria-haspopup="menu"
          :aria-expanded="menuOpen"
          @click="menuOpen = !menuOpen"
        >
          <span class="flex h-8 w-8 items-center justify-center rounded-full bg-white/20 text-xs font-bold">
            {{ initials }}
          </span>
          <span class="hidden text-left leading-tight sm:block">
            <span class="block text-sm font-semibold">{{ user?.full_name }}</span>
            <span class="block text-xs text-white/75">{{ roleLabel }}</span>
          </span>
          <svg
            class="h-4 w-4 text-white/80"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            aria-hidden="true"
          >
            <path d="m6 9 6 6 6-6" />
          </svg>
        </button>

        <div
          v-if="menuOpen"
          role="menu"
          class="absolute right-0 top-11 z-20 w-64 rounded-xl border border-[#dce7e0] bg-white p-2 text-[#17261e] shadow-lg"
        >
          <div class="px-3 py-2">
            <div class="text-sm font-semibold">{{ user?.full_name }}</div>
            <div class="break-all text-xs text-[#476053]">{{ user?.email }}</div>
            <span class="mt-1.5 inline-block rounded-full bg-[#e8f0eb] px-2 py-0.5 text-xs font-semibold text-[#204835]">
              {{ roleLabel }}
            </span>
          </div>
          <div class="my-1 border-t border-[#e4ede7]"></div>
          <button
            type="button"
            role="menuitem"
            data-testid="open-change-password"
            class="block w-full rounded-lg px-3 py-2 text-left text-sm hover:bg-[#e8f0eb]"
            @click="openPasswordModal"
          >
            Đổi mật khẩu
          </button>
          <button
            type="button"
            role="menuitem"
            data-testid="logout-button"
            :disabled="loggingOut"
            class="block w-full rounded-lg px-3 py-2 text-left text-sm text-[#93000a] hover:bg-[#ffdad6]/50 disabled:opacity-60"
            @click="handleLogout"
          >
            Đăng xuất
          </button>
        </div>
      </div>
    </div>
  </header>

  <div
    v-if="notice"
    class="mx-auto w-full max-w-7xl px-4 pt-4 sm:px-6"
  >
    <AlertBanner
      kind="ok"
      dismissible
      data-testid="app-notice"
      @dismiss="notice = ''"
    >
      {{ notice }}
    </AlertBanner>
  </div>

  <ChangePasswordModal
    v-if="passwordModalOpen"
    @close="passwordModalOpen = false"
    @changed="handlePasswordChanged"
  />
</template>
