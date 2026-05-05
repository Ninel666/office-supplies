<template>
  <div class="page">
    <div class="page-header">
      <h1>Inventory Management</h1>
    </div>
    
    <el-row :gutter="20">
      <!-- Stock In -->
      <el-col :span="12">
        <el-card>
          <template #header><span>📥 Stock In</span></template>
          <el-form :model="stockInForm" label-width="100px">
            <el-form-item label="Supply">
              <el-select v-model="stockInForm.supply_id" filterable placeholder="Select supply" style="width: 100%">
                <el-option v-for="s in supplies" :key="s.id" :label="`${s.name} (Current: ${s.stock_quantity})`" :value="s.id" />
              </el-select>
            </el-form-item>
            <el-form-item label="Quantity">
              <el-input-number v-model="stockInForm.quantity" :min="1" style="width: 100%" />
            </el-form-item>
            <el-form-item label="Remarks">
              <el-input v-model="stockInForm.remarks" placeholder="e.g., Purchase order #123" />
            </el-form-item>
            <el-form-item>
              <el-button type="success" @click="handleStockIn" :loading="stockInLoading">Confirm Stock In</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>
      
      <!-- Stock Out -->
      <el-col :span="12">
        <el-card>
          <template #header><span>📤 Stock Out</span></template>
          <el-form :model="stockOutForm" label-width="100px">
            <el-form-item label="Supply">
              <el-select v-model="stockOutForm.supply_id" filterable placeholder="Select supply" style="width: 100%">
                <el-option v-for="s in supplies" :key="s.id" :label="`${s.name} (Current: ${s.stock_quantity})`" :value="s.id" />
              </el-select>
            </el-form-item>
            <el-form-item label="Quantity">
              <el-input-number v-model="stockOutForm.quantity" :min="1" style="width: 100%" />
            </el-form-item>
            <el-form-item label="Remarks">
              <el-input v-model="stockOutForm.remarks" placeholder="e.g., Issued to Marketing" />
            </el-form-item>
            <el-form-item>
              <el-button type="warning" @click="handleStockOut" :loading="stockOutLoading">Confirm Stock Out</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>
    </el-row>
    
    <!-- Transaction History -->
    <el-card style="margin-top: 20px">
      <template #header><span>📋 Recent Transactions</span></template>
      <el-table :data="transactions" v-loading="transLoading" stripe size="small">
        <el-table-column prop="supply_name" label="Supply" min-width="150" />
        <el-table-column prop="type_name" label="Type" width="100">
          <template #default="{ row }">
            <el-tag :type="row.transaction_type === 'in' ? 'success' : 'warning'">{{ row.type_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="quantity" label="Quantity" width="100" />
        <el-table-column label="Stock Change" width="150">
          <template #default="{ row }">{{ row.before_quantity }} → {{ row.after_quantity }}</template>
        </el-table-column>
        <el-table-column prop="operator_name" label="Operator" width="120" />
        <el-table-column prop="remarks" label="Remarks" min-width="150" show-overflow-tooltip />
        <el-table-column prop="created_at" label="Time" width="160">
          <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { supplyApi } from '../api/supply'
import { inventoryApi } from '../api/inventory'

const supplies = ref([])
const transactions = ref([])
const stockInLoading = ref(false)
const stockOutLoading = ref(false)
const transLoading = ref(false)

const stockInForm = reactive({ supply_id: null, quantity: 1, remarks: '' })
const stockOutForm = reactive({ supply_id: null, quantity: 1, remarks: '' })

onMounted(() => {
  loadSupplies()
  loadTransactions()
})

async function loadSupplies() {
  const res = await supplyApi.getList({ per_page: 500 })
  if (res.code === 200) supplies.value = res.data.list
}

async function loadTransactions() {
  transLoading.value = true
  const res = await inventoryApi.getTransactions({ per_page: 20 })
  if (res.code === 200) transactions.value = res.data.list
  transLoading.value = false
}

async function handleStockIn() {
  if (!stockInForm.supply_id) return ElMessage.warning('Please select a supply')
  stockInLoading.value = true
  try {
    const res = await inventoryApi.stockIn(stockInForm)
    if (res.code === 200) {
      ElMessage.success(res.message)
      stockInForm.supply_id = null
      stockInForm.quantity = 1
      stockInForm.remarks = ''
      loadSupplies()
      loadTransactions()
    } else {
      ElMessage.error(res.message)
    }
  } catch (e) {
    // 4xx/5xx: axios interceptor already shows backend message; avoid duplicate toasts.
    if (!e.response) ElMessage.error('Stock in failed. Check your network connection.')
  } finally {
    stockInLoading.value = false
  }
}

async function handleStockOut() {
  if (!stockOutForm.supply_id) return ElMessage.warning('Please select a supply')
  stockOutLoading.value = true
  try {
    const res = await inventoryApi.stockOut(stockOutForm)
    if (res.code === 200) {
      ElMessage.success(res.message)
      stockOutForm.supply_id = null
      stockOutForm.quantity = 1
      stockOutForm.remarks = ''
      loadSupplies()
      loadTransactions()
    } else {
      ElMessage.error(res.message)
    }
  } catch (e) {
    if (!e.response) ElMessage.error('Stock out failed. Check your network connection.')
  } finally {
    stockOutLoading.value = false
  }
}

function formatDate(dateStr) {
  return dateStr ? new Date(dateStr).toLocaleString() : ''
}
</script>

<style scoped>
.page-header { margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
</style>
