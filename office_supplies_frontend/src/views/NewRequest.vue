<template>
  <div class="new-request-page">
    <div class="page-header">
      <h1>New Procurement Request</h1>
    </div>
    
    <el-card>
      <el-form :model="form" :rules="rules" ref="formRef" label-width="140px">
        <!-- Basic Info -->
        <el-divider content-position="left">Basic Information</el-divider>
        
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="Purpose" prop="purpose">
              <el-input v-model="form.purpose" placeholder="e.g., Monthly office supplies" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="Priority" prop="priority">
              <el-select v-model="form.priority" style="width: 100%">
                <el-option label="Low" value="low" />
                <el-option label="Medium" value="medium" />
                <el-option label="High" value="high" />
                <el-option label="Urgent" value="urgent" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="Expected Date">
              <el-date-picker
                v-model="form.expected_date"
                type="date"
                placeholder="Select date"
                format="YYYY-MM-DD"
                value-format="YYYY-MM-DD"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="Remarks">
              <el-input v-model="form.remarks" placeholder="Optional notes" />
            </el-form-item>
          </el-col>
        </el-row>
        
        <!-- Items -->
        <el-divider content-position="left">Request Items</el-divider>
        
        <el-table :data="form.items" border>
          <el-table-column label="Supply" min-width="200">
            <template #default="{ row, $index }">
              <el-select
                v-model="row.supply_id"
                filterable
                placeholder="Select supply"
                style="width: 100%"
                @change="handleSupplyChange($index)"
              >
                <el-option
                  v-for="supply in supplies"
                  :key="supply.id"
                  :label="`${supply.name} (Stock: ${supply.stock_quantity})`"
                  :value="supply.id"
                />
              </el-select>
            </template>
          </el-table-column>
          <el-table-column label="Supplier Quotes" min-width="260">
            <template #default="{ row }">
              <template v-if="canChooseSupplier">
                <el-select
                  v-model="row.supplier_id"
                  placeholder="Select supplier"
                  style="width: 100%"
                  :disabled="!row.supply_id || (row.quotes || []).length === 0"
                  @change="handleSupplierChange(row)"
                >
                  <el-option
                    v-for="q in (row.quotes || [])"
                    :key="q.supplier_id"
                    :label="`${q.supplier_name} — ¥${Number(q.unit_price ?? 0).toFixed(2)}`"
                    :value="q.supplier_id"
                  />
                </el-select>
              </template>
              <template v-else>
                <div v-if="row.supply_id && (row.quotes || []).length">
                  <div style="font-weight:600">
                    Lowest: ¥{{ Number(row.quotes[0].unit_price ?? 0).toFixed(2) }} ({{ row.quotes[0].supplier_name }})
                  </div>
                  <div style="color:#666;font-size:12px;margin-top:4px">
                    {{ row.quotes.length }} supplier quotes available. Purchaser will decide supplier.
                  </div>
                </div>
              </template>
              <div v-if="row.supply_id && (row.quotes || []).length === 0" style="color:#909399;font-size:12px;margin-top:6px">
                No quotes available. Using default price.
              </div>
            </template>
          </el-table-column>
          <el-table-column label="Unit Price" width="120">
            <template #default="{ row }">
              ¥{{ (row.unit_price || 0).toFixed(2) }}
            </template>
          </el-table-column>
          <el-table-column label="Quantity" width="150">
            <template #default="{ row }">
              <el-input-number v-model="row.quantity" :min="1" size="small" @change="calculateSubtotal(row)" />
            </template>
          </el-table-column>
          <el-table-column label="Subtotal" width="120">
            <template #default="{ row }">
              ¥{{ (row.subtotal || 0).toFixed(2) }}
            </template>
          </el-table-column>
          <el-table-column label="Action" width="80">
            <template #default="{ $index }">
              <el-button type="danger" size="small" @click="removeItem($index)" :disabled="form.items.length <= 1">
                <el-icon><Delete /></el-icon>
              </el-button>
            </template>
          </el-table-column>
        </el-table>
        
        <div class="items-footer">
          <el-button @click="addItem">
            <el-icon><Plus /></el-icon> Add Item
          </el-button>
          <div class="total">
            <strong>Total Amount: ¥{{ totalAmount.toFixed(2) }}</strong>
          </div>
        </div>
        
        <!-- Submit -->
        <el-divider />
        
        <el-form-item>
          <el-button type="primary" @click="handleSubmit" :loading="submitting" size="large">
            Submit Request
          </el-button>
          <el-button @click="$router.back()" size="large">Cancel</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { supplyApi } from '../api/supply'
import { procurementApi } from '../api/procurement'
import { Plus, Delete } from '@element-plus/icons-vue'
import { useUserStore } from '../stores/user'

const router = useRouter()
const userStore = useUserStore()
const formRef = ref(null)
const submitting = ref(false)
const supplies = ref([])

const canChooseSupplier = computed(() => userStore.isPurchaser)

const form = reactive({
  purpose: '',
  priority: 'medium',
  expected_date: '',
  remarks: '',
  items: [
    { supply_id: null, supplier_id: null, quotes: [], quantity: 1, unit_price: 0, subtotal: 0 }
  ]
})

const rules = {
  purpose: [{ required: true, message: 'Please enter purpose', trigger: 'blur' }]
}

const totalAmount = computed(() => {
  return form.items.reduce((sum, item) => sum + (item.subtotal || 0), 0)
})

onMounted(async () => {
  await loadSupplies()
})

async function loadSupplies() {
  try {
    const res = await supplyApi.getList({ per_page: 500 })
    if (res.code === 200) {
      supplies.value = res.data.list
    }
  } catch (error) {
    ElMessage.error('Failed to load supplies')
  }
}

function handleSupplyChange(index) {
  const item = form.items[index]
  const supply = supplies.value.find(s => s.id === item.supply_id)
  if (supply) {
    item.supplier_id = null
    item.quotes = []
    item.unit_price = supply.unit_price
    calculateSubtotal(item)

    // Load supplier quotes for this supply and default to the lowest price.
    loadQuotesForItem(item, supply)
  }
}

async function loadQuotesForItem(item, supply) {
  try {
    const res = await supplyApi.getQuotes(supply.id)
    if (res.code === 200 && Array.isArray(res.data)) {
      item.quotes = res.data
      if (item.quotes.length > 0) {
        // Default to the cheapest quote (backend sorts ascending) for budget estimate.
        // Only purchasers/admins can actually choose the supplier.
        item.supplier_id = canChooseSupplier.value ? item.quotes[0].supplier_id : null
        item.unit_price = Number(item.quotes[0].unit_price ?? supply.unit_price ?? 0)
        calculateSubtotal(item)
      }
    }
  } catch (e) {
    // Quotes are optional; fallback to default price.
  }
}

function handleSupplierChange(item) {
  const supply = supplies.value.find(s => s.id === item.supply_id)
  const q = (item.quotes || []).find(x => x.supplier_id === item.supplier_id)
  if (q) {
    item.unit_price = Number(q.unit_price ?? 0)
  } else if (supply) {
    item.unit_price = supply.unit_price
  }
  calculateSubtotal(item)
}

function calculateSubtotal(item) {
  item.subtotal = (item.unit_price || 0) * (item.quantity || 0)
}

function addItem() {
  form.items.push({ supply_id: null, supplier_id: null, quotes: [], quantity: 1, unit_price: 0, subtotal: 0 })
}

function removeItem(index) {
  if (form.items.length > 1) {
    form.items.splice(index, 1)
  }
}

async function handleSubmit() {
  if (!formRef.value) return
  
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    
    // Validate items
    const validItems = form.items.filter(item => item.supply_id && item.quantity > 0)
    if (validItems.length === 0) {
      ElMessage.error('Please add at least one item')
      return
    }
    
    submitting.value = true
    try {
      const data = {
        purpose: form.purpose,
        priority: form.priority,
        expected_date: form.expected_date,
        remarks: form.remarks,
        items: validItems.map(item => ({
          supply_id: item.supply_id,
          supplier_id: canChooseSupplier.value ? item.supplier_id : undefined,
          quantity: item.quantity
        }))
      }
      
      const res = await procurementApi.create(data)
      if (res.code === 200) {
        ElMessage.success('Request submitted successfully')
        router.push('/requests')
      } else {
        ElMessage.error(res.message)
      }
    } catch (error) {
      ElMessage.error('Submit failed')
    } finally {
      submitting.value = false
    }
  })
}
</script>

<style scoped>
.page-header {
  margin-bottom: 20px;
}

.page-header h1 {
  margin: 0;
  color: #333;
}

.items-footer {
  margin-top: 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.total {
  font-size: 18px;
  color: #409EFF;
}
</style>
