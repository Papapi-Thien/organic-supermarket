<script setup>
import { computed, reactive, ref } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { getFieldErrors, resetPassword } from "../api/client.js";
import AlertBanner from "../components/AlertBanner.vue";
import FormField from "../components/FormField.vue";
import PublicLayout from "../components/PublicLayout.vue";

const route = useRoute();
const router = useRouter();

const token = computed(() => {
  const raw = route.query?.token;
  const value = Array.isArray(raw) ? raw[0] : raw;
  return typeof value === "string" ? value.trim() : "";
});

const form = reactive({ next: "", again: "" });
const errors = reactive({ next: "", again: "" });
const formError = ref("");
const linkExpired = ref(false);
const submitting = ref(false);

const showExpired = computed(() => !token.value || linkExpired.value);

async function submit() {
  if (submitting.value) {
    return;
  }
  formError.value = "";
  errors.next = form.next ? "" : "Vui lòng nhập mật khẩu mới.";
  errors.again = form.next && form.again !== form.next ? "Mật khẩu nhập lại chưa khớp." : "";
  if (errors.next || errors.again) {
    return;
  }

  submitting.value = true;
  try {
    await resetPassword({ token: token.value, new_password: form.next });
    await router.replace({ path: "/login", query: { reset: "1" } });
  } catch (error) {
    const fieldErrors = getFieldErrors(error);
    errors.next = fieldErrors.new_password ?? "";
    if (error?.status === 400) {
      linkExpired.value = true;
    } else if (!errors.next) {
      formError.value = error?.message || "Chưa đặt lại được mật khẩu. Vui lòng thử lại.";
    }
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <PublicLayout
    title="Đặt lại mật khẩu"
    subtitle="Chọn mật khẩu mới cho tài khoản của bạn"
  >
    <template v-if="showExpired">
      <AlertBanner
        kind="error"
        data-testid="reset-expired"
      >
        Đường dẫn đã hết hạn hoặc đã được dùng. Hãy yêu cầu lại.
      </AlertBanner>
      <RouterLink
        to="/forgot-password"
        class="btn-primary w-full"
      >
        Yêu cầu đường dẫn mới
      </RouterLink>
    </template>

    <form
      v-else
      novalidate
      class="space-y-4"
      data-testid="reset-form"
      @submit.prevent="submit"
    >
      <AlertBanner
        v-if="formError"
        kind="error"
      >
        {{ formError }}
      </AlertBanner>
      <FormField
        id="npw"
        v-model="form.next"
        label="Mật khẩu mới"
        type="password"
        autocomplete="new-password"
        hint="Tối thiểu 8 ký tự."
        :error="errors.next"
      />
      <FormField
        id="npw2"
        v-model="form.again"
        label="Nhập lại mật khẩu mới"
        type="password"
        autocomplete="new-password"
        :error="errors.again"
      />
      <button
        type="submit"
        class="btn-primary w-full"
        :disabled="submitting"
      >
        {{ submitting ? "Đang lưu..." : "Đặt mật khẩu mới" }}
      </button>
    </form>
  </PublicLayout>
</template>
