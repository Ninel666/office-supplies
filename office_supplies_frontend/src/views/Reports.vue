<template>
  <div class="reports-page">
    <div class="page-header">
      <h1>Reports & Analytics</h1>
      <el-radio-group v-model="period" @change="fetchAll" size="small">
        <el-radio-button :label="7">7 Days</el-radio-button>
        <el-radio-button :label="30">30 Days</el-radio-button>
        <el-radio-button :label="90">90 Days</el-radio-button>
      </el-radio-group>
    </div>

    <!-- Row 1: trend + dept cost -->
    <el-row :gutter="20" class="chart-row">
      <el-col :span="14">
        <el-card>
          <template #header><span>Procurement Amount Trend</span></template>
          <div ref="trendChartRef" class="chart-container" />
        </el-card>
      </el-col>
      <el-col :span="10">
        <el-card>
          <template #header><span>Department Cost Ranking</span></template>
          <div ref="deptChartRef" class="chart-container" />
        </el-card>
      </el-col>
    </el-row>

    <!-- Row 2: pie + stock flow (warehouse/admin) / supplier ranking (purchaser) -->
    <el-row :gutter="20" class="chart-row">
      <el-col :span="12">
        <el-card>
          <template #header><span>Stock Value by Category</span></template>
          <div ref="pieChartRef" class="chart-container" />
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card v-if="userStore.isWarehouse">
          <template #header><span>Daily Stock In vs Out</span></template>
          <div ref="flowChartRef" class="chart-container" />
        </el-card>
        <el-card v-else>
          <template #header><span>Request Status Distribution</span></template>
          <div ref="statusChartRef" class="chart-container" />
        </el-card>
      </el-col>
    </el-row>

    <!-- Row 3: inventory turnover table -->
    <el-card v-if="userStore.isWarehouse || userStore.isAdmin">
      <template #header>
        <span>Inventory Turnover Rate (Last 30 Days)</span>
        <el-tooltip content="Turnover rate = items dispatched in 30 days / current stock. Higher means faster consumption." placement="top">
          <el-icon style="margin-left:6px;cursor:pointer"><InfoFilled /></el-icon>
        </el-tooltip>
      </template>
      <el-table :data="turnoverData" stripe size="small" :default-sort="{ prop: 'turnover_rate', order: 'descending' }">
        <el-table-column prop="supply_name" label="Supply" show-overflow-tooltip />
        <el-table-column prop="category_name" label="Category" width="130" />
        <el-table-column prop="current_stock" label="Stock" width="90" />
        <el-table-column prop="out_30days" label="Out (30d)" width="100" />
        <el-table-column prop="turnover_rate" label="Turnover Rate" width="130" sortable>
          <template #default="{ row }">
            <el-tag v-if="row.turnover_rate !== null" :type="turnoverTagType(row.turnover_rate)" size="small">
              {{ row.turnover_rate }}
            </el-tag>
            <span v-else style="color:#ccc">N/A</span>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- Supplier ranking table (purchaser/admin) -->
    <el-card v-if="userStore.isPurchaser" style="margin-top:20px">
      <template #header><span>Supplier Ranking (Completed Orders)</span></template>
      <el-table :data="supplierData" stripe size="small">
        <el-table-column type="index" label="#" width="50" />
        <el-table-column prop="supplier_name" label="Supplier" />
        <el-table-column prop="order_count" label="Orders" width="90" />
        <el-table-column prop="total_amount" label="Total Amount" width="140">
          <template #default="{ row }">¥{{ row.total_amount.toFixed(2) }}</template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { reportsApi } from '../api/reports'
import { useUserStore } from '../stores/user'
import { InfoFilled } from '@element-plus/icons-vue'
import * as echarts from 'echarts'

const userStore = useUserStore()
const period = ref(30)
const turnoverData = ref([])
const supplierData = ref([])

// Chart DOM refs
const trendChartRef = ref(null)
const deptChartRef = ref(null)
const pieChartRef = ref(null)
const flowChartRef = ref(null)
const statusChartRef = ref(null)

// ECharts instances
let trendChart, deptChart, pieChart, flowChart, statusChart

function initCharts() {
  trendChart = echarts.init(trendChartRef.value)
  deptChart = echarts.init(deptChartRef.value)
  pieChart = echarts.init(pieChartRef.value)
  if (userStore.isWarehouse) {
    flowChart = echarts.init(flowChartRef.value)
  } else {
    statusChart = echarts.init(statusChartRef.value)
  }
}

async function fetchAll() {
  await Promise.all([
    fetchTrend(),
    fetchDeptCost(),
    fetchCategoryPie(),
    userStore.isWarehouse ? fetchStockFlow() : fetchStatusDist(),
    fetchTurnover(),
    userStore.isPurchaser ? fetchSupplierRanking() : Promise.resolve()
  ])
}

async function fetchTrend() {
  try {
    const res = await reportsApi.getProcurementTrend({ days: period.value })
    if (res.code !== 200) return
    trendChart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
      xAxis: { type: 'category', data: res.data.dates, boundaryGap: false },
      yAxis: { type: 'value', name: '¥' },
      series: [{
        name: 'Amount',
        type: 'line',
        data: res.data.values,
        smooth: true,
        areaStyle: { opacity: 0.15 },
        itemStyle: { color: '#409EFF' }
      }]
    })
  } catch {}
}

async function fetchDeptCost() {
  try {
    const res = await reportsApi.getDepartmentCost({ days: period.value })
    if (res.code !== 200) return
    deptChart.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
      xAxis: { type: 'value', name: '¥' },
      yAxis: { type: 'category', data: res.data.categories },
      series: [{
        name: 'Amount',
        type: 'bar',
        data: res.data.values,
        itemStyle: { color: '#67C23A' }
      }]
    })
  } catch {}
}

async function fetchCategoryPie() {
  try {
    const res = await reportsApi.getCategoryDistribution()
    if (res.code !== 200) return
    pieChart.setOption({
      tooltip: { trigger: 'item', formatter: '{b}: ¥{c} ({d}%)' },
      // Use a scrollable legend and avoid label crowding in small containers
      legend: {
        type: 'scroll',
        orient: 'vertical',
        left: 0,
        top: 'middle',
        bottom: 10,
        textStyle: { fontSize: 12 },
        pageIconSize: 10,
        pageTextStyle: { fontSize: 11 }
      },
      series: [{
        name: 'Stock Value',
        type: 'pie',
        // Slightly smaller ring so the full chart fits cleanly
        radius: ['34%', '58%'],
        avoidLabelOverlap: false,
        center: ['72%', '50%'],
        label: { show: false },
        labelLine: { show: false },
        data: res.data,
        emphasis: { itemStyle: { shadowBlur: 10, shadowOffsetX: 0, shadowColor: 'rgba(0,0,0,0.5)' } }
      }]
    })
  } catch {}
}

async function fetchStockFlow() {
  try {
    const res = await reportsApi.getStockFlow({ days: period.value })
    if (res.code !== 200) return
    flowChart.setOption({
      tooltip: { trigger: 'axis' },
      legend: { data: ['Stock In', 'Stock Out'] },
      grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
      xAxis: { type: 'category', data: res.data.dates, boundaryGap: false },
      yAxis: { type: 'value', name: 'Units' },
      series: [
        { name: 'Stock In', type: 'line', data: res.data.in_values, smooth: true, itemStyle: { color: '#67C23A' } },
        { name: 'Stock Out', type: 'line', data: res.data.out_values, smooth: true, itemStyle: { color: '#F56C6C' } }
      ]
    })
  } catch {}
}

async function fetchStatusDist() {
  try {
    const res = await reportsApi.getRequestStatusDistribution()
    if (res.code !== 200) return
    statusChart.setOption({
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      legend: { bottom: 6, left: 'center', type: 'scroll' },
      series: [{
        name: 'Status',
        type: 'pie',
        // Make the pie a bit smaller to leave room for labels
        radius: '52%',
        center: ['50%', '45%'],
        avoidLabelOverlap: true,
        label: {
          show: true,
          formatter: (p) => String(p.name ?? ''),
          overflow: 'break',
          width: 110
        },
        labelLine: { length: 10, length2: 10 },
        labelLayout: { hideOverlap: true },
        data: res.data,
        emphasis: { itemStyle: { shadowBlur: 10, shadowOffsetX: 0, shadowColor: 'rgba(0,0,0,0.5)' } }
      }]
    })
  } catch {}
}

async function fetchTurnover() {
  try {
    const res = await reportsApi.getInventoryTurnover()
    if (res.code === 200) turnoverData.value = res.data
  } catch {}
}

async function fetchSupplierRanking() {
  try {
    const res = await reportsApi.getSupplierRanking({ days: period.value })
    if (res.code === 200) supplierData.value = res.data
  } catch {}
}

function turnoverTagType(rate) {
  if (rate > 2) return 'danger'
  if (rate > 1) return 'warning'
  return 'success'
}

onMounted(async () => {
  await nextTick()
  initCharts()
  await fetchAll()

  window.addEventListener('resize', () => {
    trendChart?.resize()
    deptChart?.resize()
    pieChart?.resize()
    flowChart?.resize()
    statusChart?.resize()
  })
})
</script>

<style scoped>
.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
}
.page-header h1 { margin: 0; color: #333; }

.chart-row { margin-bottom: 20px; }

.chart-container {
  height: 360px;
  width: 100%;
}
</style>