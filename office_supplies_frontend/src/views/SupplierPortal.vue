<template>
  <div class="page">
    <div class="page-header">
      <h1>Supplier Portal</h1>
      <div class="subtitle">Maintain your quotes and product images. Submit new product listings for review.</div>
    </div>

    <el-card style="margin-bottom:16px">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
        <div>
          <div style="font-weight:600">New product listing</div>
          <div style="color:#666;font-size:12px">Submit a product for admin approval. After approval, it becomes available in the Supply List.</div>
        </div>
        <el-button type="primary" @click="openRequestDialog">Request New Product</el-button>
      </div>
    </el-card>

    <el-card>
      <template #header>
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap">
          <span style="font-weight:600">Your quotes</span>
          <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">
            <el-select v-model="supplyCategoryId" clearable placeholder="Supply category" style="width:220px" @change="load">
              <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
            </el-select>
            <div class="card-hint">
              Turn off <strong>Listed</strong> to delist your offer: buyers will not see your price or image for that item until you list again. The supply stays in the catalog.
            </div>
          </div>
        </div>
      </template>
      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="supply_name" label="Supply" min-width="200" show-overflow-tooltip />
        <el-table-column prop="unit" label="Unit" width="90" />
        <el-table-column prop="default_unit_price" label="Default Price" width="120">
          <template #default="{ row }">
            ¥{{ Number(row.default_unit_price ?? 0).toFixed(2) }}
          </template>
        </el-table-column>
        <el-table-column label="Your Quote" width="140">
          <template #default="{ row }">
            <el-input-number
              v-model="row._edit.unit_price"
              :min="0"
              :precision="2"
              size="small"
              style="width: 120px"
            />
          </template>
        </el-table-column>
        <el-table-column label="Your Image URL" min-width="260">
          <template #default="{ row }">
            <el-input v-model="row._edit.image_url" placeholder="https://..." size="small" />
            <div v-if="row._edit.image_url" style="margin-top:8px">
              <el-image
                :src="row._edit.image_url"
                style="width:56px;height:56px;border-radius:10px"
                fit="cover"
                :preview-src-list="[row._edit.image_url]"
                preview-teleported
              />
            </div>
          </template>
        </el-table-column>
        <el-table-column label="Listed" width="100">
          <template #default="{ row }">
            <el-switch v-model="row._edit.is_active" />
          </template>
        </el-table-column>
        <el-table-column label="Action" width="120" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" size="small" :loading="row._saving" @click="saveRow(row)">Save</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-card style="margin-top:16px">
      <template #header><span>My Product Requests</span></template>
      <el-table :data="productRequests" v-loading="reqLoading" stripe>
        <el-table-column prop="name" label="Name" min-width="180" show-overflow-tooltip />
        <el-table-column prop="category_name" label="Category" width="140" />
        <el-table-column prop="unit" label="Unit" width="90" />
        <el-table-column prop="unit_price" label="Proposed Price" width="140">
          <template #default="{ row }">¥{{ Number(row.unit_price ?? 0).toFixed(2) }}</template>
        </el-table-column>
        <el-table-column prop="status" label="Status" width="110">
          <template #default="{ row }">
            <el-tag :type="row.status === 'approved' ? 'success' : (row.status === 'rejected' ? 'danger' : 'warning')" size="small">
              {{ row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="admin_comment" label="Admin Comment" min-width="220" show-overflow-tooltip />
        <el-table-column prop="created_at" label="Created" width="170">
          <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="requestDialogVisible" title="Request New Product" width="560px">
      <el-form :model="requestForm" label-width="140px">
        <el-form-item label="Name" required>
          <el-input v-model="requestForm.name" placeholder="e.g., A4 Copy Paper" />
        </el-form-item>
        <el-form-item label="Unit" required>
          <el-input v-model="requestForm.unit" placeholder="e.g., pack, box, piece" />
        </el-form-item>
        <el-form-item label="Category (optional)">
          <el-select v-model="requestForm.category_id" clearable placeholder="Select category" style="width:100%">
            <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="Proposed Unit Price" required>
          <el-input-number v-model="requestForm.unit_price" :min="0" :precision="2" style="width:100%" />
        </el-form-item>
        <el-form-item label="Image URL">
          <el-input v-model="requestForm.image_url" placeholder="https://..." />
        </el-form-item>
        <el-form-item label="Description">
          <el-input v-model="requestForm.description" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="Remarks">
          <el-input v-model="requestForm.remarks" type="textarea" :rows="2" placeholder="Optional notes for admin" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="requestDialogVisible = false">Cancel</el-button>
        <el-button type="primary" :loading="requestSubmitting" @click="submitProductRequest">Submit</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { supplyApi } from '../api/supply'
import { useUserStore } from '../stores/user'
import { useRouter } from 'vue-router'

const userStore = useUserStore()
const router = useRouter()
const loading = ref(false)
const rows = ref([])

const reqLoading = ref(false)
const productRequests = ref([])
const requestDialogVisible = ref(false)
const requestSubmitting = ref(false)
const categories = ref([])
const supplyCategoryId = ref(null)
const requestForm = ref({
  name: '',
  unit: 'piece',
  category_id: null,
  description: '',
  unit_price: 0,
  image_url: '',
  remarks: ''
})

onMounted(async () => {
  if (userStore.user?.role !== 'supplier') router.push('/')
  loadProductRequests()
  await loadCategories()
  supplyCategoryId.value = guessDefaultSupplyCategoryId()
  load()
})

async function load() {
  loading.value = true
  try {
    const res = await supplyApi.supplierMyQuotes({ category_id: supplyCategoryId.value || undefined })
    if (res.code === 200) {
      rows.value = (res.data || []).map(r => ({
        ...r,
        _saving: false,
        _edit: {
          unit_price: Number(r.quote?.unit_price ?? r.default_unit_price ?? 0),
          image_url: r.quote?.image_url ?? '',
          is_active: r.quote?.is_active ?? true
        }
      }))
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } finally {
    loading.value = false
  }
}

async function saveRow(row) {
  row._saving = true
  try {
    const res = await supplyApi.supplierUpsertMyQuote({
      supply_id: row.supply_id,
      unit_price: row._edit.unit_price,
      image_url: row._edit.image_url,
      is_active: row._edit.is_active
    })
    if (res.code === 200) {
      ElMessage.success('Saved')
      row.quote = res.data
      if (res.data) {
        row._edit.unit_price = Number(res.data.unit_price ?? row._edit.unit_price)
        row._edit.image_url = res.data.image_url ?? ''
        row._edit.is_active = Boolean(res.data.is_active)
      }
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } catch (e) {
    const msg = e?.response?.data?.message
    ElMessage.error(msg || 'Failed')
  } finally {
    row._saving = false
  }
}

function formatDate(dateStr) {
  return dateStr ? new Date(dateStr).toLocaleString() : ''
}

function openRequestDialog() {
  requestForm.value = { name: '', unit: 'piece', category_id: null, description: '', unit_price: 0, image_url: '', remarks: '' }
  requestDialogVisible.value = true
}

async function loadProductRequests() {
  reqLoading.value = true
  try {
    const res = await supplyApi.supplierListProductRequests()
    if (res.code === 200) productRequests.value = res.data || []
  } finally {
    reqLoading.value = false
  }
}

async function loadCategories() {
  const res = await supplyApi.getCategories()
  if (res.code === 200) categories.value = res.data || []
}

function guessDefaultSupplyCategoryId() {
  const supplierCat = (userStore.user?.supplier_category_name || '').toLowerCase()
  const byName = (name) =>
    (categories.value || []).find(c => (c.name || '').toLowerCase() === name.toLowerCase())?.id

  if (supplierCat.includes('food') || supplierCat.includes('食物')) return byName('Food')
  if (supplierCat.includes('water') || supplierCat.includes('饮用水')) return byName('Drinking Water')
  if (supplierCat.includes('文具') || supplierCat.includes('stationery')) return byName('Office Stationery')
  return null
}

async function submitProductRequest() {
  if (!requestForm.value.name || !requestForm.value.unit || requestForm.value.unit_price === null || requestForm.value.unit_price === undefined) {
    ElMessage.error('Please fill in name, unit, and unit price')
    return
  }
  requestSubmitting.value = true
  try {
    const res = await supplyApi.supplierCreateProductRequest(requestForm.value)
    if (res.code === 200) {
      ElMessage.success('Submitted for review')
      requestDialogVisible.value = false
      loadProductRequests()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } catch (e) {
    const msg = e?.response?.data?.message
    ElMessage.error(msg || 'Failed')
  } finally {
    requestSubmitting.value = false
  }
}
</script>

<style scoped>
.page-header { margin-bottom: 16px; }
.page-header h1 { margin: 0; color: #333; }
.subtitle { color: #666; margin-top: 6px; }
.card-hint { color: #666; font-size: 12px; font-weight: normal; margin-top: 6px; line-height: 1.45; }
</style>

