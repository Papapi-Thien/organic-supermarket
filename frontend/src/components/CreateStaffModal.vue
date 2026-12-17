<script setup>
import { reactive, ref } from "vue";
import { createStaff, getFieldErrors } from "../api/client.js";
import AlertBanner from "./AlertBanner.vue";
import FormField from "./FormField.vue";
import ModalShell from "./ModalShell.vue";

const emit = defineEmits(["close", "created"]);

const form = reactive({ full_name: "", email: "", password: "" });
const errors = reactive({ full_name: "", email: "", password: "" });
const formError = ref("");
const submitting = ref(false);

function resetErrors() {
  errors.full_name = "";
  errors.email = "";
  errors.password = "";
  formError.value = "";
}

async function submit() {
  if (submitting.value) {
    return;
  }
  resetErrors();

  if (!form.full_name.trim()) {
    errors.full_name = "Vui lòng nhập họ và tên.";
  }
  if (!form.email.trim()) {
    errors.email = "Vui lòng nhập email.";
  }
  if (!form.password) {
    errors.password = "Vui lòng nhập mật khẩu ban đầu.";
  }
  if (errors.full_name || errors.email || errors.password) {
    return;
  }

  submitting.value = true;
  try {
    const response = await createStaff({
      full_name: form.full_name.trim(),
      email: form.email.trim(),
      password: form.password,
    });
    emit("created", response?.data ?? null);
  } catch (error) {
    const fieldErrors = getFieldErrors(error);
    errors.full_name = fieldErrors.full_name ?? "";
    errors.email = fieldErrors.email ?? "";
    errors.password = fieldErrors.password ?? "";
    if (error?.status === 409) {
      errors.email = error.message;
    } else if (!errors.full_name && !errors.email && !errors.password) {
      formError.value = error?.message || "Chưa tạo được tài khoản. Vui lòng thử lại.";
    }
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <ModalShell
    title="Tạo tài khoản nhân viên"
    :busy="submitting"
    @close="emit('close')"
  >
    <form
      novalidate
      @submit.prevent="submit"
    >
      <div class="mt-4 space-y-3">
        <AlertBanner
          v-if="formError"
          kind="error"
        >
          {{ formError }}
        </AlertBanner>
        <FormField
          id="cname"
          v-model="form.full_name"
          label="Họ và tên"
          placeholder="Nguyễn Văn A"
          autocomplete="off"
          :error="errors.full_name"
        />
        <FormField
          id="cemail"
          v-model="form.email"
          label="Email"
          type="email"
          placeholder="ten@auaufood.vn"
          autocomplete="off"
          :error="errors.email"
        />
        <FormField
          id="cpw"
          v-model="form.password"
          label="Mật khẩu ban đầu"
          type="password"
          autocomplete="new-password"
          hint="Tối thiểu 8 ký tự. Nhân viên nên đổi mật khẩu ngay sau lần đăng nhập đầu."
          :error="errors.password"
        />
      </div>
      <div class="mt-4 flex justify-end gap-2">
        <button
          type="button"
          class="btn-secondary"
          :disabled="submitting"
          @click="emit('close')"
        >
          Hủy
        </button>
        <button
          type="submit"
          class="btn-primary"
          :disabled="submitting"
        >
          {{ submitting ? "Đang tạo..." : "Tạo tài khoản" }}
        </button>
      </div>
    </form>
  </ModalShell>
</template>
