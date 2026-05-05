<template>
  <div class="supplies-page">
    <div class="page-header">
      <h1>Supplies</h1>
      <el-button v-if="userStore.isAdmin" type="primary" @click="showAddDialog">
        <el-icon><Plus /></el-icon> Add Supply
      </el-button>
    </div>
    
    <!-- Filters -->
    <el-card class="filter-card">
      <el-form :inline="true" :model="filters">
        <el-form-item label="Keyword">
          <el-input v-model="filters.keyword" placeholder="Search by name" clearable @clear="loadData" />
        </el-form-item>
        <el-form-item label="Category">
          <el-select v-model="filters.category_id" placeholder="All Categories" clearable>
            <el-option v-for="cat in categories" :key="cat.id" :label="cat.name" :value="cat.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="Low Stock Only">
          <el-switch v-model="filters.low_stock" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadData">Search</el-button>
        </el-form-item>
      </el-form>
    </el-card>
    
    <!-- Table -->
    <el-card>
      <el-table :data="supplies" v-loading="loading" stripe>
        <el-table-column label="Image" width="80">
          <template #default="{ row }">
            <el-image
              v-if="row.image_url"
              :src="row.image_url"
              style="width:48px;height:48px;border-radius:8px"
              fit="cover"
              :preview-src-list="[row.image_url]"
              preview-teleported
            />
            <div v-else style="width:48px;height:48px;border-radius:8px;background:#f2f3f5" />
          </template>
        </el-table-column>
        <el-table-column prop="name" label="Name" min-width="150" />
        <el-table-column prop="category_name" label="Category" width="120" />
        <el-table-column prop="supplier_name" label="Supplier" width="120" />
        <el-table-column prop="unit" label="Unit" width="80" />
        <el-table-column prop="unit_price" label="Unit Price" width="100">
          <template #default="{ row }">
            ¥{{ row.unit_price.toFixed(2) }}
          </template>
        </el-table-column>
        <el-table-column prop="stock_quantity" label="Stock" width="100">
          <template #default="{ row }">
            <el-tag :type="row.is_low_stock ? 'danger' : 'success'">
              {{ row.stock_quantity }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="min_stock_level" label="Min Level" width="100" />
        <el-table-column label="Actions" width="260" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="openFeedbackDialog(row)">Feedback</el-button>
            <el-button v-if="userStore.isAdmin" size="small" @click="showEditDialog(row)">Edit</el-button>
            <el-button v-if="userStore.isAdmin" size="small" type="danger" @click="handleDelete(row)">Delete</el-button>
          </template>
        </el-table-column>
      </el-table>
      
      <!-- Pagination -->
      <div class="pagination">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.per_page"
          :total="pagination.total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next"
          @size-change="loadData"
          @current-change="loadData"
        />
      </div>
    </el-card>
    
    <!-- Add/Edit Dialog -->
    <el-dialog v-model="dialogVisible" :title="isEdit ? 'Edit Supply' : 'Add Supply'" width="500px">
      <el-form :model="form" :rules="rules" ref="formRef" label-width="120px">
        <el-form-item label="Name" prop="name">
          <el-input v-model="form.name" />
        </el-form-item>
        <el-form-item label="Category" prop="category_id">
          <el-select v-model="form.category_id" placeholder="Select Category" style="width: 100%">
            <el-option v-for="cat in categories" :key="cat.id" :label="cat.name" :value="cat.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="Supplier" prop="supplier_id">
          <el-select v-model="form.supplier_id" placeholder="Select Supplier" style="width: 100%">
            <el-option v-for="sup in suppliers" :key="sup.id" :label="sup.name" :value="sup.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="Unit" prop="unit">
          <el-input v-model="form.unit" placeholder="e.g., piece, box, pack" />
        </el-form-item>
        <el-form-item label="Unit Price" prop="unit_price">
          <el-input-number v-model="form.unit_price" :min="0" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="Image URL">
          <el-input v-model="form.image_url" placeholder="https://..." />
          <div v-if="form.image_url" style="margin-top:10px">
            <el-image
              :src="form.image_url"
              style="width:120px;height:120px;border-radius:12px"
              fit="cover"
              :preview-src-list="[form.image_url]"
              preview-teleported
            />
          </div>
        </el-form-item>
        <el-form-item label="Min Stock Level" prop="min_stock_level">
          <el-input-number v-model="form.min_stock_level" :min="0" style="width: 100%" />
        </el-form-item>
        <el-form-item label="Max Stock Level" prop="max_stock_level">
          <el-input-number v-model="form.max_stock_level" :min="0" style="width: 100%" />
        </el-form-item>
        <el-form-item label="Lead Time (Days)">
          <el-input-number v-model="form.lead_time_days" :min="1" style="width: 100%" />
        </el-form-item>
        <el-form-item label="Description">
          <el-input v-model="form.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">Cancel</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="submitting">Save</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="feedbackVisible"
      :title="feedbackSupply ? `Feedback — ${feedbackSupply.name}` : 'Feedback'"
      width="640px"
      destroy-on-close
      @closed="onFeedbackClosed"
    >
      <div v-if="feedbackSupply" class="feedback-section">
        <div class="feedback-hint">Share quality notes or suggestions for this catalog item. Visible to colleagues and admins.</div>
        <el-form label-position="top">
          <el-form-item label="Rating (optional)">
            <el-rate v-model="feedbackForm.rating" clearable :max="5" />
          </el-form-item>
          <el-form-item label="Comment" required>
            <el-input
              v-model="feedbackForm.comment"
              type="textarea"
              :rows="4"
              maxlength="4000"
              show-word-limit
              placeholder="e.g. packaging damaged, wrong specs, works well…"
            />
          </el-form-item>
        </el-form>
        <el-button type="primary" :loading="feedbackSubmitting" @click="submitFeedback">Submit feedback</el-button>
      </div>
      <el-divider content-position="left">Recent feedback</el-divider>
      <el-table :data="feedbackList" v-loading="feedbackLoading" stripe max-height="280" size="small">
        <el-table-column prop="created_at" label="When" width="160">
          <template #default="{ row }">{{ formatFeedbackDate(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="★" width="70">
          <template #default="{ row }">{{ row.rating ?? '—' }}</template>
        </el-table-column>
        <el-table-column prop="user_real_name" label="Who" width="110" show-overflow-tooltip />
        <el-table-column prop="department_name" label="Dept" width="100" show-overflow-tooltip />
        <el-table-column prop="comment" label="Comment" min-width="160" show-overflow-tooltip />
      </el-table>
      <div v-if="feedbackTotal > feedbackList.length" class="feedback-more">
        <el-button text type="primary" @click="loadFeedbackPage">Load more</el-button>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { supplyApi } from '../api/supply'
import { useUserStore } from '../stores/user'
import { Plus } from '@element-plus/icons-vue'

const userStore = useUserStore()
const loading = ref(false)
const submitting = ref(false)
const dialogVisible = ref(false)
const isEdit = ref(false)
const formRef = ref(null)

const feedbackVisible = ref(false)
const feedbackSupply = ref(null)
const feedbackList = ref([])
const feedbackTotal = ref(0)
const feedbackPage = ref(1)
const feedbackLoading = ref(false)
const feedbackSubmitting = ref(false)
const feedbackForm = reactive({
  rating: undefined,
  comment: ''
})

const supplies = ref([])
const categories = ref([])
const suppliers = ref([])

const filters = reactive({
  keyword: '',
  category_id: null,
  low_stock: false
})

const pagination = reactive({
  page: 1,
  per_page: 20,
  total: 0
})

const form = reactive({
  id: null,
  name: '',
  category_id: null,
  supplier_id: null,
  unit: 'piece',
  unit_price: 0,
  image_url: '',
  min_stock_level: 10,
  max_stock_level: 1000,
  lead_time_days: 7,
  description: ''
})

const rules = {
  name: [{ required: true, message: 'Please enter name', trigger: 'blur' }],
  unit: [{ required: true, message: 'Please enter unit', trigger: 'blur' }],
  unit_price: [{ required: true, message: 'Please enter price', trigger: 'blur' }]
}

onMounted(async () => {
  await loadCategories()
  await loadSuppliers()
  await loadData()
})

async function loadCategories() {
  try {
    const res = await supplyApi.getCategories()
    if (res.code === 200) {
      categories.value = res.data
    }
  } catch (error) {
    console.error('Failed to load categories')
  }
}

async function loadSuppliers() {
  try {
    const res = await supplyApi.getSuppliers({ per_page: 100 })
    if (res.code === 200) {
      suppliers.value = res.data.list
    }
  } catch (error) {
    console.error('Failed to load suppliers')
  }
}

async function loadData() {
  loading.value = true
  try {
    const params = {
      page: pagination.page,
      per_page: pagination.per_page,
      keyword: filters.keyword || undefined,
      category_id: filters.category_id ?? undefined
    }
    if (filters.low_stock) params.low_stock = true

    const res = await supplyApi.getList(params)
    if (res.code === 200) {
      supplies.value = res.data.list
      pagination.total = res.data.total
    }
  } catch (error) {
    ElMessage.error('Failed to load supplies')
  } finally {
    loading.value = false
  }
}

function showAddDialog() {
  isEdit.value = false
  Object.assign(form, {
    id: null,
    name: '',
    category_id: null,
    supplier_id: null,
    unit: 'piece',
    unit_price: 0,
    image_url: '',
    min_stock_level: 10,
    max_stock_level: 1000,
    lead_time_days: 7,
    description: ''
  })
  dialogVisible.value = true
}

function showEditDialog(row) {
  isEdit.value = true
  Object.assign(form, row)
  dialogVisible.value = true
}

async function handleSubmit() {
  if (!formRef.value) return
  
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    
    submitting.value = true
    try {
      const res = isEdit.value 
        ? await supplyApi.update(form.id, form)
        : await supplyApi.create(form)
      
      if (res.code === 200) {
        ElMessage.success(isEdit.value ? 'Updated successfully' : 'Created successfully')
        dialogVisible.value = false
        loadData()
      } else {
        ElMessage.error(res.message)
      }
    } catch (error) {
      const status = error.response?.status
      // 403/401 已在 api 拦截器里提示，避免重复弹出 “Operation failed”
      if (status !== 403 && status !== 401) {
        ElMessage.error(error.response?.data?.message || 'Operation failed')
      }
    } finally {
      submitting.value = false
    }
  })
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm('Are you sure to delete this supply?', 'Warning', {
      type: 'warning'
    })
    
    const res = await supplyApi.delete(row.id)
    if (res.code === 200) {
      ElMessage.success('Deleted successfully')
      loadData()
    } else {
      ElMessage.error(res.message)
    }
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('Delete failed')
    }
  }
}

function formatFeedbackDate(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleString()
}

async function openFeedbackDialog(row) {
  feedbackSupply.value = row
  feedbackForm.rating = undefined
  feedbackForm.comment = ''
  feedbackPage.value = 1
  feedbackList.value = []
  feedbackTotal.value = 0
  feedbackVisible.value = true
  await loadFeedbackList(true)
}

function onFeedbackClosed() {
  feedbackSupply.value = null
}

async function loadFeedbackList(reset) {
  if (!feedbackSupply.value) return
  if (reset) {
    feedbackPage.value = 1
    feedbackList.value = []
  }
  feedbackLoading.value = true
  try {
    const res = await supplyApi.listSupplyFeedback(feedbackSupply.value.id, {
      page: feedbackPage.value,
      per_page: 20
    })
    if (res.code === 200) {
      const d = res.data || {}
      const list = d.list || []
      feedbackTotal.value = d.total ?? list.length
      if (reset) feedbackList.value = list
      else feedbackList.value = [...feedbackList.value, ...list]
    } else {
      ElMessage.error(res.message || 'Failed to load feedback')
    }
  } catch {
    ElMessage.error('Failed to load feedback')
  } finally {
    feedbackLoading.value = false
  }
}

async function loadFeedbackPage() {
  feedbackPage.value += 1
  await loadFeedbackList(false)
}

async function submitFeedback() {
  const c = (feedbackForm.comment || '').trim()
  if (c.length < 3) {
    ElMessage.warning('Please enter at least 3 characters')
    return
  }
  if (!feedbackSupply.value) return
  feedbackSubmitting.value = true
  try {
    const body = { comment: c }
    if (feedbackForm.rating != null && feedbackForm.rating > 0) body.rating = feedbackForm.rating
    const res = await supplyApi.createSupplyFeedback(feedbackSupply.value.id, body)
    if (res.code === 200) {
      ElMessage.success(res.message || 'Submitted')
      feedbackForm.comment = ''
      feedbackForm.rating = undefined
      await loadFeedbackList(true)
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || 'Failed')
  } finally {
    feedbackSubmitting.value = false
  }
}
</script>

<style scoped>
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.page-header h1 {
  margin: 0;
  color: #333;
}

.filter-card {
  margin-bottom: 20px;
}

.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}

.feedback-section { margin-bottom: 8px; }
.feedback-hint { color: #666; font-size: 13px; margin-bottom: 12px; line-height: 1.45; }
.feedback-more { margin-top: 8px; text-align: center; }
</style>
