// One shared Axios instance for every backend call.
// baseURL "/api" works because vite.config.js proxies /api to FastAPI (port 8000).
import axios from 'axios'

export const api = axios.create({
    baseURL: '/api',
    timeout: 15000,
})

export async function getHealth() {
    const response = await api.get('/health')
    return response.data
}

export async function getDbHealth() {
    const response = await api.get('/health/db')
    return response.data
}