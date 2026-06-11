<script setup>
import { computed, onMounted, reactive, ref, watch } from "vue";
import { parkingApi } from "../api/parking";
import StatusBadge from "../components/StatusBadge.vue";

const spaces = ref([]);
const orders = ref([]);
const message = ref("");
const quote = ref(null);
const entryForm = reactive({
  plate_number: "",
  space_code: "",
});
const calcForm = reactive({
  entry_time: new Date(Date.now() - 90 * 60 * 1000).toISOString().slice(0, 16),
  exit_time: new Date().toISOString().slice(0, 16),
});
const billingRules = reactive({
  free_minutes: 15,
  hourly_rate: 8,
  daily_cap: 80,
});
const rulesDirty = ref(false);
const rulesSaving = ref(false);
const calcMessage = ref("");

const freeSpaces = computed(() => spaces.value.filter((space) => ["free", "reserved"].includes(space.status)));
const parkingOrders = computed(() => orders.value.filter((order) => order.status === "parking"));

async function loadData() {
  const [spaceData, orderData, rulesData] = await Promise.all([
    parkingApi.getSpaces(),
    parkingApi.getOrders(),
    parkingApi.getBillingRules(),
  ]);
  spaces.value = spaceData.items;
  orders.value = orderData.items;
  if (!entryForm.space_code && freeSpaces.value[0]) entryForm.space_code = freeSpaces.value[0].code;
  Object.assign(billingRules, rulesData);
  rulesDirty.value = false;
}

watch(
  () => [billingRules.free_minutes, billingRules.hourly_rate, billingRules.daily_cap],
  () => {
    rulesDirty.value = true;
  }
);

async function createEntry() {
  message.value = "";
  try {
    await parkingApi.entry(entryForm);
    entryForm.plate_number = "";
    await loadData();
    message.value = "入场登记成功";
  } catch (err) {
    message.value = err.message;
  }
}

async function calculate() {
  calcMessage.value = "";
  quote.value = null;
  try {
    const payload = {
      entry_time: calcForm.entry_time,
      exit_time: calcForm.exit_time,
      free_minutes: billingRules.free_minutes,
      hourly_rate: billingRules.hourly_rate,
      daily_cap: billingRules.daily_cap,
    };
    quote.value = await parkingApi.calculate(payload);
  } catch (err) {
    calcMessage.value = err.message;
  }
}

async function saveBillingRules() {
  rulesSaving.value = true;
  calcMessage.value = "";
  try {
    const result = await parkingApi.updateBillingRules({
      free_minutes: Number(billingRules.free_minutes),
      hourly_rate: Number(billingRules.hourly_rate),
      daily_cap: Number(billingRules.daily_cap),
    });
    Object.assign(billingRules, result);
    rulesDirty.value = false;
    calcMessage.value = "计费规则已保存";
  } catch (err) {
    calcMessage.value = err.message;
  } finally {
    rulesSaving.value = false;
  }
}

async function closeOrder(order) {
  const result = await parkingApi.exit(order.id, { exit_time: new Date().toISOString().slice(0, 16) });
  message.value = `${order.plate_number} 已结算，金额 ¥${result.amount}`;
  await loadData();
}

onMounted(loadData);
</script>

<template>
  <div class="page-stack">
    <header class="page-header">
      <div>
        <h2>临时停车计费</h2>
        <p>登记入场、试算费用并完成离场结算。</p>
      </div>
    </header>

    <div class="billing-grid">
      <form class="form-panel" @submit.prevent="createEntry">
        <h3>车辆入场</h3>
        <label>车牌号<input v-model="entryForm.plate_number" required /></label>
        <label>
          车位
          <select v-model="entryForm.space_code" required>
            <option v-for="space in freeSpaces" :key="space.id" :value="space.code">{{ space.code }}</option>
          </select>
        </label>
        <button class="primary-button" type="submit">登记入场</button>
        <p v-if="message" class="hint-text">{{ message }}</p>
      </form>

      <form class="form-panel" @submit.prevent="calculate">
        <h3>费用试算</h3>
        <label>入场时间<input v-model="calcForm.entry_time" type="datetime-local" required /></label>
        <label>离场时间<input v-model="calcForm.exit_time" type="datetime-local" required /></label>
        <button class="secondary-button" type="submit">计算费用</button>
        <p v-if="quote" class="quote-text">
          停车 {{ quote.duration_hours }} 小时，应收 ¥{{ quote.amount }}
          <span class="muted">（免费 {{ quote.free_minutes }} 分钟，单价 ¥{{ quote.rate }}/小时，封顶 ¥{{ quote.daily_cap }}/天）</span>
        </p>
        <p v-if="calcMessage" class="hint-text">{{ calcMessage }}</p>
      </form>

      <form class="form-panel" @submit.prevent="saveBillingRules">
        <h3>计费规则</h3>
        <label>
          免费时长（分钟）
          <input v-model.number="billingRules.free_minutes" type="number" min="0" step="1" required />
        </label>
        <label>
          小时单价（元）
          <input v-model.number="billingRules.hourly_rate" type="number" min="0" step="0.5" required />
        </label>
        <label>
          每日封顶（元）
          <input v-model.number="billingRules.daily_cap" type="number" min="0" step="1" required />
        </label>
        <button class="primary-button" type="submit" :disabled="rulesSaving">
          {{ rulesSaving ? "保存中..." : (rulesDirty ? "保存规则" : "规则已保存") }}
        </button>
        <p class="hint-text" v-if="rulesDirty">提示：修改规则后点击「计算费用」立即按新规则试算，无需先保存。</p>
      </form>
    </div>

    <section class="table-section">
      <h3>在场车辆</h3>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>订单</th>
              <th>车牌</th>
              <th>车位</th>
              <th>入场时间</th>
              <th>状态</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="order in parkingOrders" :key="order.id">
              <td>#{{ order.id }}</td>
              <td>{{ order.plate_number }}</td>
              <td>{{ order.space_code }}</td>
              <td>{{ order.entry_time }}</td>
              <td><StatusBadge :status="order.status" /></td>
              <td><button class="small-button" type="button" @click="closeOrder(order)">离场结算</button></td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>
