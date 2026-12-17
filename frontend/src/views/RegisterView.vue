<script setup>
import { reactive, ref } from "vue";
import { RouterLink, useRouter } from "vue-router";
import { getFieldErrors, register } from "../api/client.js";
import AlertBanner from "../components/AlertBanner.vue";
import FormField from "../components/FormField.vue";
import PublicLayout from "../components/PublicLayout.vue";

const router = useRouter();

const form = reactive({ full_name: "", email: "", password: "" });
const errors = reactive({ full_name: "", email: "", password: "" });
const formError = ref("");
const submitting = ref(false);

async function submit() {
  if (submitting.value) {
    return;
  }
  formError.value = "";
  errors.full_name = form.full_name.trim() ? "" : "Vui lòng nhập họ và tên.";
  errors.email = form.email.trim() ? "" : "Vui lòng nhập email.";
  errors.password = form.password ? "" : "Vui lòng nhập mật khẩu.";
  if (errors.full_name || errors.email || errors.password) {
    return;
  }

  submitting.value = true;
  try {
    await register({
      full_name: form.full_name.trim(),
      email: form.email.trim(),
      password: form.password,
    });
    await router.replace({ path: "/login", query: { registered: "1" } });
  } catch (error) {
    const fieldErrors = getFieldErrors(error);
    errors.full_name = fieldErrors.full_name ?? "";
    errors.email = fieldErrors.email ?? "";
    errors.password = fieldErrors.password ?? "";
    if (error?.status === 409) {
      errors.email = "Email này đã được đăng ký. Hãy đăng nhập hoặc dùng email khác.";
    } else if (!errors.full_name && !errors.email && !errors.password) {
      formError.value = error?.message || "Chưa tạo được tài khoản. Vui lòng thử lại.";
    }
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <PublicLayout
    title="Đăng ký tài khoản"
    subtitle="Dành cho khách hàng của AUAU Food"
  >
    <form
      novalidate
      class="space-y-4"
      data-testid="register-form"
      @submit.prevent="submit"
    >
      <AlertBanner
        v-if="formError"
        kind="error"
      >
        {{ formError }}
      </AlertBanner>
      <FormField
        id="name"
        v-model="form.full_name"
        label="Họ và tên"
        placeholder="Nguyễn Văn A"
        autocomplete="name"
        :error="errors.full_name"
      />
      <FormField
        id="remail"
        v-model="form.email"
        label="Email"
        type="email"
        placeholder="ten@email.com"
        autocomplete="email"
        :error="errors.email"
      />
      <FormField
        id="rpw"
        v-model="form.password"
        label="Mật khẩu"
        type="password"
        autocomplete="new-password"
        hint="Tối thiểu 8 ký tự."
        :error="errors.password"
      />
      <button
        type="submit"
        class="btn-primary w-full"
        :disabled="submitting"
      >
        {{ submitting ? "Đang tạo tài khoản..." : "Tạo tài khoản" }}
      </button>
      <p class="text-center text-sm text-[#476053]">
        Đã có tài khoản?
        <RouterLink
          to="/login"
          class="font-semibold text-[#204835] underline"
        >
          Đăng nhập
        </RouterLink>
      </p>
    </form>
  </PublicLayout>
</template>
