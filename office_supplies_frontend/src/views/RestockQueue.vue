<template>
  <div class="page">
    <div class="page-header">
      <h1>Purchasing Queue — Restock Requests</h1>
    </div>

    <el-card>
      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="request_no" label="Request No" width="160" />
        <el-table-column prop="status_name" label="Status" width="140" />
        <el-table-column label="Items" min-width="300">
          <template #default="{ row }">
            <div v-for="it in row.items || []" :key="it.id">
              {{ it.supply_name }} × {{ it.quantity }}
              <span v-if="it.suggested_quantity != null" style="color:#888"> (suggest: {{ it.suggested_quantity }})</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="approved_by_name" label="Approved by" width="140" />
        <el-table-column prop="approved_at" label="Approved at" width="170">
          <template #default="{ row }">{{ fmt(row.approved_at) }}</template>
        </el-table-column>
        <el-table-column label="Actions" width="220" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" :disabled="row.status !== 'approved'" @click="openConvert(row)">
              Convert to Plan
            </el-button>
            <el-button v-if="row.procurement_plan_id" size="small" @click="$router.push(`/plans`)">
              View Plans
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="convertVisible" title="Convert to Procurement Plan (draft)" width="520px">
      <el-form :model="convertForm" label-width="120px">
        <el-form-item label="Title" required>
          <el-input v-model="convertForm.title" placeholder="e.g., Restock for warehouse" />
        </el-form-item>
        <el-form-item label="Supplier (opt)">
          <el-select
            v-model="supplierCategoryFilter"
            clearable
            placeholder="Category filter"
            style="width: 180px; margin-right: 8px"
          >
            <el-option v-for="c in supplierCategories" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
          <el-select v-model="convertForm.supplier_id" filterable clearable placeholder="Optional; leave empty for cheapest quote">
            <el-option
              v-for="s in filteredSuppliers"
              :key="s.id"
              :label="`${s.name}${s.category_name ? ` (${s.category_name})` : ''}`"
              :value="s.id"
            />
          </el-select>
          <div v-if="current?.items?.length" style="margin-top:8px">
            <el-button
              v-for="it in current.items"
              :key="it.id"
              size="small"
              @click="openCompare(it)"
              style="margin-right:8px;margin-top:6px"
            >
              Compare: {{ it.supply_name }}
            </el-button>
          </div>
        </el-form-item>
        <el-form-item label="Remarks (opt)">
          <el-input v-model="convertForm.remarks" type="textarea" :rows="2" placeholder="Optional" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="convertVisible = false">Cancel</el-button>
        <el-button type="primary" :loading="converting" @click="doConvert">Convert</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="quoteVisible" title="Supplier quote comparison" width="720px">
      <div style="margin-bottom:10px;color:#666">
        Supply: <strong>{{ quoteSupplyName }}</strong>
      </div>
      <el-table :data="quoteRows" v-loading="quoteLoading" stripe>
        <el-table-column prop="supplier_name" label="Supplier" min-width="200" />
        <el-table-column prop="unit_price" label="Unit price" width="140">
          <template #default="{ row }">¥{{ Number(row.unit_price ?? 0).toFixed(2) }}</template>
        </el-table-column>
        <el-table-column prop="image_url" label="Image" width="110">
          <template #default="{ row }">
            <el-image
              v-if="row.image_url"
              :src="row.image_url"
              style="width:56px;height:56px;border-radius:10px"
              fit="cover"
              :preview-src-list="[row.image_url]"
              preview-teleported
            />
            <span v-else style="color:#999">N/A</span>
          </template>
        </el-table-column>
        <el-table-column label="Action" width="140" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" @click="useSupplier(row)">
              Use supplier
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <template #footer>
        <el-button @click="quoteVisible = false">Close</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { restockApi } from '../api/restock'
import { supplyApi } from '../api/supply'

const loading = ref(false)
const rows = ref([])
const suppliers = ref([])
const supplierCategories = ref([])
const supplierCategoryFilter = ref(null)

const filteredSuppliers = computed(() => {
  const cid = supplierCategoryFilter.value
  if (!cid) return suppliers.value
  return (suppliers.value || []).filter(s => Number(s.category_id) === Number(cid))
})

const convertVisible = ref(false)
const converting = ref(false)
const current = ref(null)
const convertForm = reactive({
  title: '',
  supplier_id: null,
  remarks: ''
})

const quoteVisible = ref(false)
const quoteLoading = ref(false)
const quoteRows = ref([])
const quoteSupplyName = ref('')
const quoteSupplyId = ref(null)

function fmt(s) {
  return s ? new Date(s).toLocaleString() : ''
}

async function load() {
  loading.value = true
  try {
    const res = await restockApi.list({ approved_queue: true })
    if (res.code === 200) rows.value = res.data
  } finally {
    loading.value = false
  }
}

async function loadSuppliers() {
  const res = await supplyApi.getSuppliers({ per_page: 200 })
  if (res.code === 200) suppliers.value = res.data.list || res.data || []
}

async function loadSupplierCategories() {
  const res = await supplyApi.listSupplierCategories()
  if (res.code === 200) supplierCategories.value = res.data || []
}

function openConvert(row) {
  current.value = row
  convertForm.title = `Restock plan for ${row.request_no}`
  convertForm.supplier_id = null
  convertForm.remarks = ''
  convertVisible.value = true
}

async function openCompare(item) {
  quoteSupplyName.value = item.supply_name
  quoteSupplyId.value = item.supply_id
  quoteVisible.value = true
  quoteLoading.value = true
  quoteRows.value = []
  try {
    const res = await supplyApi.getQuotes(item.supply_id)
    if (res.code === 200) quoteRows.value = res.data || []
    else ElMessage.error(res.message || 'Failed to load quotes')
  } finally {
    quoteLoading.value = false
  }
}

function useSupplier(quoteRow) {
  convertForm.supplier_id = quoteRow.supplier_id
  ElMessage.success(`Selected supplier: ${quoteRow.supplier_name}`)
  quoteVisible.value = false
}

async function doConvert() {
  if (!convertForm.title.trim()) return ElMessage.warning('Title is required')
  converting.value = true
  try {
    const payload = {
      title: convertForm.title,
      supplier_id: convertForm.supplier_id,
      remarks: convertForm.remarks
    }
    const res = await restockApi.toPlan(current.value.id, payload)
    if (res.code === 200) {
      ElMessage.success('Converted to draft plan')
      convertVisible.value = false
      load()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } finally {
    converting.value = false
  }
}

onMounted(() => {
  load()
  loadSuppliers()
  loadSupplierCategories()
})
</script>

<style scoped>
.page-header { margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
</style>

