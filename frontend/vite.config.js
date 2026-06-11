import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';
// 開發時把 /api 代理到 FastAPI（http://localhost:8000），避免 CORS 問題
export default defineConfig({
    plugins: [vue()],
    server: {
        port: 5173,
        proxy: {
            '/api': 'http://localhost:8000',
        },
    },
});
