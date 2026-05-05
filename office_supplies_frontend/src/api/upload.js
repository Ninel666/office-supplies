import api from './index'

export const uploadApi = {
  uploadImage(file) {
    const fd = new FormData()
    fd.append('file', file)
    return api.post('/upload/image', fd, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  }
}

