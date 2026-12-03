import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const backend = path.resolve(root, '../backend')
const python = process.platform === 'win32' ? path.join(backend, '.venv/Scripts/python.exe') : path.join(backend, '.venv/bin/python')
if (!existsSync(python)) {
  console.error('未找到后端虚拟环境。请先运行 python -m venv backend/.venv 并安装 backend/requirements.txt')
  process.exit(1)
}
const api = spawn(python, ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000'], { cwd: backend, stdio: 'inherit' })
const vite = spawn(process.execPath, [path.join(root, 'node_modules/vite/bin/vite.js'), ...process.argv.slice(2)], { cwd: root, stdio: 'inherit' })
let closing = false
function close(code = 0) {
  if (closing) return
  closing = true
  if (!api.killed) api.kill()
  if (!vite.killed) vite.kill()
  setTimeout(() => process.exit(code), 150)
}
api.on('exit', code => { if (!closing && code) close(code) })
vite.on('exit', code => close(code || 0))
process.on('SIGINT', () => close(0))
process.on('SIGTERM', () => close(0))
