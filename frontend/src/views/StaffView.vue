<script setup>
import { onMounted, ref } from "vue";
import { fetchStaff, setUserActive } from "../api/client.js";
import AlertBanner from "../components/AlertBanner.vue";
import AppHeader from "../components/AppHeader.vue";
import CreateStaffModal from "../components/CreateStaffModal.vue";
import ModalShell from "../components/ModalShell.vue";
import { authStore } from "../stores/auth.js";

const staff = ref([]);
const loading = ref(true);
const errorMessage = ref("");
const successMessage = ref("");

const createOpen = ref(false);
const confirmTarget = ref(null);
const confirmBusy = ref(false);
const confirmError = ref("");

function formatCreatedAt(value) {
  if (!value) {
    return "-";
  }
  const text = String(value);
  const hasZone = /(Z|[+-]\d{2}:?\d{2})$/.test(text);
  const date = new Date(hasZone ? text : `${text}Z`);
  if (Number.isNaN(date.getTime())) {
    return "-";
  }
  const dd = String(date.getDate()).padStart(2, "0");
  const mm = String(date.getMonth() + 1).padStart(2, "0");
  return `${dd}/${mm}/${date.getFullYear()}`;
}

async function loadStaff() {
  loading.value = true;
  errorMessage.value = "";
  try {
    const response = await fetchStaff();
    if (!Array.isArray(response?.data)) {
      throw new Error("Phản hồi danh sách nhân viên từ máy chủ không đúng định dạng.");
    }
    staff.value = response.data;
  } catch (error) {
    errorMessage.value =
      error?.message || "Không thể kết nối tới máy chủ. Vui lòng thử lại.";
  } finally {
    loading.value = false;
  }
}

function handleCreated(created) {
  createOpen.value = false;
  successMessage.value = `Đã tạo tài khoản cho ${created?.full_name ?? "nhân viên mới"}.`;
  loadStaff();
}

function askToggle(member) {
  confirmError.value = "";
  confirmTarget.value = member;
}

function closeConfirm() {
  if (!confirmBusy.value) {
    confirmTarget.value = null;
    confirmError.value = "";
  }
}

async function confirmToggle() {
  const member = confirmTarget.value;
  if (!member || confirmBusy.value) {
    return;
  }
  confirmBusy.value = true;
  confirmError.value = "";
  const nextActive = !member.is_active;
  try {
    const response = await setUserActive(member.id, nextActive);
    const updated = response?.data;
    if (updated) {
      staff.value = staff.value.map((item) => (item.id === updated.id ? updated : item));
    }
    successMessage.value = nextActive
      ? `Đã mở lại tài khoản ${member.full_name}.`
      : `Đã khóa tài khoản ${member.full_name}. Người này đã bị đăng xuất.`;
    confirmTarget.value = null;
  } catch (error) {
    confirmError.value = error?.message || "Chưa cập nhật được tài khoản. Vui lòng thử lại.";
  } finally {
    confirmBusy.value = false;
  }
}

onMounted(loadStaff);
</script>

<template>
  <div
    data-testid="staff-screen"
    class="flex min-h-screen flex-col bg-[#f3f7f4] font-['Inter',system-ui,sans-serif] text-[#17261e]"
  >
    <AppHeader />

    <main class="mx-auto w-full max-w-7xl flex-1 px-4 py-7 sm:px-6">
      <div class="space-y-6">
        <AlertBanner
          v-if="successMessage"
          kind="ok"
          dismissible
          data-testid="staff-success-banner"
          @dismiss="successMessage = ''"
        >
          {{ successMessage }}
        </AlertBanner>

        <section class="flex flex-col justify-between gap-3 md:flex-row md:items-end">
          <div class="space-y-1">
            <p class="page-kicker">AUAU Food · Quản trị</p>
            <h1 class="page-title">Nhân viên</h1>
            <p class="text-sm text-[#476053]">
              Tạo tài khoản nhân viên, khóa hoặc mở lại khi cần.
            </p>
          </div>
          <button
            type="button"
            data-testid="staff-create-button"
            class="btn-primary self-start md:self-auto"
            @click="createOpen = true"
          >
            Tạo nhân viên
          </button>
        </section>

        <div
          v-if="loading"
          data-testid="staff-loading"
          class="space-y-3 rounded-2xl border border-[#dce7e0] bg-white p-5"
        >
          <div
            v-for="n in 3"
            :key="n"
            class="h-10 animate-pulse rounded-lg bg-[#e8f0eb]"
          ></div>
          <p class="text-sm text-[#476053]">Đang tải danh sách nhân viên...</p>
        </div>

        <div
          v-else-if="errorMessage"
          data-testid="staff-error"
          class="rounded-2xl border border-[#ffdad6] bg-white p-8 text-center"
        >
          <p class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] font-semibold text-[#93000a]">
            Không tải được danh sách
          </p>
          <p class="mt-1 text-sm text-[#476053]">{{ errorMessage }}</p>
          <button
            type="button"
            data-testid="staff-retry-button"
            class="btn-secondary mt-4"
            @click="loadStaff"
          >
            Thử lại
          </button>
        </div>

        <div
          v-else-if="staff.length === 0"
          data-testid="staff-empty"
          class="rounded-2xl border border-dashed border-[#dce7e0] bg-white p-10 text-center"
        >
          <p class="font-['Plus_Jakarta_Sans',system-ui,sans-serif] font-semibold">
            Chưa có nhân viên nào
          </p>
          <p class="mt-1 text-sm text-[#476053]">
            Tạo tài khoản đầu tiên để nhân viên có thể đăng nhập.
          </p>
          <button
            type="button"
            class="btn-primary mt-4"
            @click="createOpen = true"
          >
            Tạo nhân viên
          </button>
        </div>

        <section
          v-else
          data-testid="staff-list"
          class="overflow-hidden rounded-2xl border border-[#dce7e0] bg-white shadow-sm"
        >
          <div class="overflow-x-auto">
            <table class="w-full min-w-[620px] text-left text-sm">
              <thead class="bg-[#e8f0eb] text-xs uppercase tracking-wider text-[#476053]">
                <tr>
                  <th class="px-4 py-2">Họ tên</th>
                  <th class="px-4 py-2">Email</th>
                  <th class="px-4 py-2">Trạng thái</th>
                  <th class="px-4 py-2">Ngày tạo</th>
                  <th class="px-4 py-2 text-right">Thao tác</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-if="authStore.state.user"
                  class="bg-[#f3f7f4]"
                  data-testid="staff-self-row"
                >
                  <td class="px-4 py-3 font-semibold">
                    {{ authStore.state.user.full_name }}
                    <span class="ml-1 rounded-full bg-[#204835] px-2 py-0.5 text-xs font-semibold text-white">Bạn</span>
                  </td>
                  <td class="px-4 py-3">{{ authStore.state.user.email }}</td>
                  <td class="px-4 py-3">
                    <span class="rounded-full bg-emerald-100 px-2.5 py-1 text-xs font-semibold text-emerald-900">
                      Đang hoạt động
                    </span>
                  </td>
                  <td class="px-4 py-3 tabular-nums">-</td>
                  <td class="px-4 py-3 text-right">
                    <button
                      type="button"
                      disabled
                      class="cursor-not-allowed rounded-lg border border-[#e4ede7] px-3 py-1.5 text-xs font-semibold text-[#6b8275]"
                      title="Không thể khóa chính mình"
                    >
                      Khóa
                    </button>
                    <div class="mt-1 text-xs text-[#6b8275]">Không thể khóa chính mình</div>
                  </td>
                </tr>
                <tr
                  v-for="member in staff"
                  :key="member.id"
                  class="border-t border-[#e4ede7]"
                  data-testid="staff-row"
                >
                  <td class="px-4 py-3 font-semibold">{{ member.full_name }}</td>
                  <td class="px-4 py-3">{{ member.email }}</td>
                  <td class="px-4 py-3">
                    <span
                      class="rounded-full px-2.5 py-1 text-xs font-semibold"
                      :class="
                        member.is_active
                          ? 'bg-emerald-100 text-emerald-900'
                          : 'bg-[#ffdad6] text-[#93000a]'
                      "
                    >
                      {{ member.is_active ? "Đang hoạt động" : "Đã khóa" }}
                    </span>
                  </td>
                  <td class="px-4 py-3 tabular-nums">{{ formatCreatedAt(member.created_at) }}</td>
                  <td class="px-4 py-3 text-right">
                    <button
                      type="button"
                      class="rounded-lg border px-3 py-1.5 text-xs font-semibold"
                      :class="
                        member.is_active
                          ? 'border-[#ffdad6] text-[#93000a] hover:bg-[#ffdad6]/50'
                          : 'border-[#dce7e0] text-[#204835] hover:bg-[#e8f0eb]'
                      "
                      @click="askToggle(member)"
                    >
                      {{ member.is_active ? "Khóa" : "Mở lại" }}
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </main>

    <CreateStaffModal
      v-if="createOpen"
      @close="createOpen = false"
      @created="handleCreated"
    />

    <ModalShell
      v-if="confirmTarget"
      :title="confirmTarget.is_active ? 'Khóa tài khoản này?' : 'Mở lại tài khoản này?'"
      :busy="confirmBusy"
      @close="closeConfirm"
    >
      <p class="mt-2 text-sm text-[#476053]">
        <template v-if="confirmTarget.is_active">
          <b>{{ confirmTarget.full_name }}</b>
          sẽ bị đăng xuất ngay và không đăng nhập được cho tới khi bạn mở lại.
        </template>
        <template v-else>
          <b>{{ confirmTarget.full_name }}</b>
          sẽ đăng nhập lại được bình thường.
        </template>
      </p>
      <AlertBanner
        v-if="confirmError"
        kind="error"
        class="mt-3"
      >
        {{ confirmError }}
      </AlertBanner>
      <div class="mt-4 flex justify-end gap-2">
        <button
          type="button"
          class="btn-secondary"
          :disabled="confirmBusy"
          @click="closeConfirm"
        >
          Hủy
        </button>
        <button
          type="button"
          data-testid="staff-confirm-button"
          :class="confirmTarget.is_active ? 'btn-danger' : 'btn-primary'"
          :disabled="confirmBusy"
          @click="confirmToggle"
        >
          {{ confirmTarget.is_active ? "Khóa tài khoản" : "Mở lại" }}
        </button>
      </div>
    </ModalShell>
  </div>
</template>
