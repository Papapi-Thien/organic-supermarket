<script setup>
import { ref } from "vue";
import { RouterLink } from "vue-router";
import { forgotPassword, getFieldErrors } from "../api/client.js";
import AlertBanner from "../components/AlertBanner.vue";
import FormField from "../components/FormField.vue";
import PublicLayout from "../components/PublicLayout.vue";

const email = ref("");
const emailError = ref("");
const formError = ref("");
const submitting = ref(false);
const sent = ref(false);

async function submit() {
  if (submitting.value) {
    return;
  }
  formError.value = "";
  emailError.value = email.value.trim() ? "" : "Vui lòng nhập email.";
  if (emailError.value) {
    return;
  }

  submitting.value = true;
  try {
    await forgotPassword({ email: email.value.trim() });
    sent.value = true;
  } catch (error) {
    const fieldErrors = getFieldErrors(error);
    emailError.value = fieldErrors.email ?? "";
    if (!emailError.value) {
      formError.value = error?.message || "Chưa gửi được yêu cầu. Vui lòng thử lại.";
    }
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <PublicLayout
    title="Quên mật khẩu"
    subtitle="Lấy lại quyền truy cập tài khoản"
  >
    <template v-if="sent">
      <AlertBanner
        kind="ok"
        data-testid="forgot-sent"
      >
        Nếu email tồn tại, chúng tôi đã gửi hướng dẫn đặt lại mật khẩu. Đường dẫn có hiệu lực trong 30 phút.
      </AlertBanner>
      <RouterLink
        to="/login"
        class="btn-secondary w-full"
      >
        Về trang đăng nhập
      </RouterLink>
    </template>

    <form
      v-else
      novalidate
      class="space-y-4"
      data-testid="forgot-form"
      @submit.prevent="submit"
    >
      <AlertBanner
        v-if="formError"
        kind="error"
      >
        {{ formError }}
      </AlertBanner>
      <p class="text-sm text-[#476053]">
        Nhập email đã đăng ký. Chúng tôi sẽ gửi đường dẫn để đặt mật khẩu mới.
      </p>
      <FormField
        id="femail"
        v-model="email"
        label="Email"
        type="email"
        placeholder="ten@email.com"
        autocomplete="email"
        :error="emailError"
      />
      <button
        type="submit"
        class="btn-primary w-full"
        :disabled="submitting"
      >
        {{ submitting ? "Đang gửi..." : "Gửi hướng dẫn" }}
      </button>
      <p class="text-center text-sm">
        <RouterLink
          to="/login"
          class="font-semibold text-[#204835] underline"
        >
          Quay lại đăng nhập
        </RouterLink>
      </p>
    </form>
  </PublicLayout>
</template>
