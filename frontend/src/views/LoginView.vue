<script setup>
import { computed, reactive, ref } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import AlertBanner from "../components/AlertBanner.vue";
import FormField from "../components/FormField.vue";
import PublicLayout from "../components/PublicLayout.vue";
import { authStore } from "../stores/auth.js";
import { safeRedirectPath } from "../utils/redirect.js";

const route = useRoute();
const router = useRouter();

const form = reactive({ email: "", password: "" });
const errors = reactive({ email: "", password: "" });
const formError = ref("");
const submitting = ref(false);

const notice = computed(() => {
  const query = route.query ?? {};
  if (query.reason === "expired") {
    return {
      kind: "warn",
      text: "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.",
    };
  }
  if (query.registered === "1") {
    return { kind: "ok", text: "Tạo tài khoản thành công. Hãy đăng nhập." };
  }
  if (query.reset === "1") {
    return {
      kind: "ok",
      text: "Đã đặt lại mật khẩu. Hãy đăng nhập bằng mật khẩu mới.",
    };
  }
  return null;
});

async function submit() {
  if (submitting.value) {
    return;
  }
  formError.value = "";
  errors.email = form.email.trim() ? "" : "Vui lòng nhập email.";
  errors.password = form.password ? "" : "Vui lòng nhập mật khẩu.";
  if (errors.email || errors.password) {
    return;
  }

  submitting.value = true;
  try {
    const user = await authStore.login({
      email: form.email.trim(),
      password: form.password,
    });
    let target = safeRedirectPath(route.query?.redirect);
    if (target) {
      // Trang cũ không hợp với vai trò vừa đăng nhập thì vào trang mặc định của vai trò
      const roles = router.resolve(target).meta?.roles;
      if (Array.isArray(roles) && !roles.includes(user.role)) {
        target = "";
      }
    }
    await router.replace(target || authStore.defaultRouteForRole(user.role));
  } catch (error) {
    formError.value =
      error?.message || "Chưa đăng nhập được. Vui lòng thử lại sau ít phút.";
    form.password = "";
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <PublicLayout
    title="Đăng nhập"
    subtitle="Chào mừng trở lại AUAU Food"
  >
    <form
      novalidate
      class="space-y-4"
      data-testid="login-form"
      @submit.prevent="submit"
    >
      <AlertBanner
        v-if="formError"
        kind="error"
        data-testid="login-error"
      >
        {{ formError }}
      </AlertBanner>
      <AlertBanner
        v-else-if="notice"
        :kind="notice.kind"
        data-testid="login-notice"
      >
        {{ notice.text }}
      </AlertBanner>

      <FormField
        id="email"
        v-model="form.email"
        label="Email"
        type="email"
        placeholder="ten@email.com"
        autocomplete="username"
        :error="errors.email"
      />
      <FormField
        id="pw"
        v-model="form.password"
        label="Mật khẩu"
        type="password"
        placeholder="Nhập mật khẩu"
        autocomplete="current-password"
        :error="errors.password"
      />
      <div class="text-right">
        <RouterLink
          to="/forgot-password"
          class="link-action"
        >
          Quên mật khẩu?
        </RouterLink>
      </div>
      <button
        type="submit"
        class="btn-primary w-full"
        :disabled="submitting"
      >
        {{ submitting ? "Đang đăng nhập..." : "Đăng nhập" }}
      </button>
      <p class="text-center text-sm text-[#476053]">
        Chưa có tài khoản?
        <RouterLink
          to="/register"
          class="font-semibold text-[#204835] underline"
        >
          Đăng ký
        </RouterLink>
      </p>
    </form>
  </PublicLayout>
</template>
