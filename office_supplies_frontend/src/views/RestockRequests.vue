<template>
  <div class="page">
    <div class="page-header">
      <h1>Warehouse Restock Requests</h1>
      <el-button type="primary" @click="dialogVisible = true">New Restock Request</el-button>
    </div>

    <el-card>
      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="request_no" label="Request No" width="160" />
        <el-table-column prop="status_name" label="Status" width="160" />
        <el-table-column prop="created_at" label="Created" width="180">
          <template #default="{ row }">{{ fmt(row.created_at) }}</template>
        </el-table-column>
        <el-table-column prop="admin_comment" label="Admin comment" min-width="200" show-overflow-tooltip />
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" title="New Restock Request" width="760px">
      <el-form :model="form" label-width="110px">
        <el-form-item label="Remarks">
          <el-input v-model="form.remarks" placeholder="Optional" />
        </el-form-item>

        <el-form-item label="Items">
          <el-table :data="form.items" size="small" border>
            <el-table-column label="Supply" min-width="220">
              <template #default="{ row }">
                <el-select v-model="row.supply_id" filterable placeholder="Select supply" style="width: 100%">
                  <el-option
                    v-for="s in supplies"
                    :key="s.id"
                    :label="`${s.name} (stock: ${s.stock_quantity})`"
                    :value="s.id"
                  />
                </el-select>
              </template>
            </el-table-column>
            <el-table-column label="Quantity" width="140">
              <template #default="{ row }">
                <el-input-number v-model="row.quantity" :min="1" :max="100000" />
              </template>
            </el-table-column>
            <el-table-column label="Reason" min-width="220">
              <template #default="{ row }">
                <el-input v-model="row.reason" placeholder="Optional" />
              </template>
            </el-table-column>
            <el-table-column label="Actions" width="110">
              <template #default="{ $index }">
                <el-button size="small" type="danger" @click="removeLine($index)">Remove</el-button>
              </template>
            </el-table-column>
          </el-table>
          <div style="margin-top: 10px">
            <el-button @click="addLine">Add line</el-button>
          </div>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">Cancel</el-button>
        <el-button type="primary" :loading="submitting" @click="submit">Submit</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { restockApi } from '../api/restock'
import { supplyApi } from '../api/supply'

const loading = ref(false)
const rows = ref([])
const supplies = ref([])

const dialogVisible = ref(false)
const submitting = ref(false)
const form = reactive({
  remarks: '',
  items: [{ supply_id: null, quantity: 1, reason: '' }]
})

function fmt(s) {
  return s ? new Date(s).toLocaleString() : ''
}

function addLine() {
  form.items.push({ supply_id: null, quantity: 1, reason: '' })
}
function removeLine(i) {
  form.items.splice(i, 1)
  if (form.items.length === 0) addLine()
}

async function load() {
  loading.value = true
  try {
    const res = await restockApi.list({ scope: 'my' })
    if (res.code === 200) rows.value = res.data
  } finally {
    loading.value = false
  }
}

async function loadSupplies() {
  const res = await supplyApi.getList({ per_page: 200 })
  if (res.code === 200) supplies.value = res.data.list || []
}

async function submit() {
  submitting.value = true
  try {
    const cleaned = form.items
      .filter(x => x.supply_id && Number(x.quantity) > 0)
      .map(x => ({ supply_id: x.supply_id, quantity: Number(x.quantity), reason: x.reason }))
    if (!cleaned.length) {
      ElMessage.warning('Please add at least one valid item')
      return
    }
    const res = await restockApi.create({ remarks: form.remarks, items: cleaned })
    if (res.code === 200) {
      ElMessage.success('Submitted')
      dialogVisible.value = false
      form.remarks = ''
      form.items = [{ supply_id: null, quantity: 1, reason: '' }]
      load()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } finally {
    submitting.value = false
  }
}

onMounted(() => {
  load()
  loadSupplies()
})
</script>

<style scoped>
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}
</style>

