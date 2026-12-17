<script setup>
import { reactive, ref } from "vue";
import { changePassword, getFieldErrors } from "../api/client.js";
import AlertBanner from "./AlertBanner.vue";
import FormField from "./FormField.vue";
import ModalShell from "./ModalShell.vue";

const emit = defineEmits(["close", "changed"]);

const form = reactive({ current: "", next: "", again: "" });
const errors = reactive({ current: "", next: "", again: "" });
const formError = ref("");
const submitting = ref(false);

function resetErrors() {
  errors.current = "";
  errors.next = "";
  errors.again = "";
  formError.value = "";
}

async function submit() {
  if (submitting.value) {
    return;
  }
  resetErrors();

  if (!form.current) {
    errors.current = "Vui lòng nhập mật khẩu hiện tại.";
  }
  if (!form.next) {
    errors.next = "Vui lòng nhập mật khẩu mới.";
  }
  if (form.next && form.again !== form.next) {
    errors.again = "Mật khẩu nhập lại chưa khớp.";
  }
  if (errors.current || errors.next || errors.again) {
    return;
  }

  submitting.value = true;
  try {
    await changePassword({ current_password: form.current, new_password: form.next });
    emit("changed");
  } catch (error) {
    const fieldErrors = getFieldErrors(error);
    if (fieldErrors.current_password) {
      errors.current = fieldErrors.current_password;
    }
    if (fieldErrors.new_password) {
      errors.next = fieldErrors.new_password;
    }
    if (errors.current || errors.next) {
      return;
    }
    if (error?.status === 400) {
      // Máy chủ cố ý trả 400 khi mật khẩu hiện tại sai
      errors.current = error.message;
    } else {
      formError.value = error?.message || "Chưa đổi được mật khẩu. Vui lòng thử lại.";
    }
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <ModalShell
    title="Đổi mật khẩu"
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
          id="opw"
          v-model="form.current"
          label="Mật khẩu hiện tại"
          type="password"
          autocomplete="current-password"
          :error="errors.current"
        />
        <FormField
          id="mpw"
          v-model="form.next"
          label="Mật khẩu mới"
          type="password"
          autocomplete="new-password"
          hint="Tối thiểu 8 ký tự."
          :error="errors.next"
        />
        <FormField
          id="mpw2"
          v-model="form.again"
          label="Nhập lại mật khẩu mới"
          type="password"
          autocomplete="new-password"
          :error="errors.again"
        />
      </div>
      <p class="mt-3 rounded-lg bg-[#e8f0eb] px-3 py-2 text-xs text-[#476053]">
        Đổi xong, các thiết bị khác đang đăng nhập bằng tài khoản này sẽ bị đăng xuất.
      </p>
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
          {{ submitting ? "Đang lưu..." : "Lưu mật khẩu" }}
        </button>
      </div>
    </form>
  </ModalShell>
</template>
