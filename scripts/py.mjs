// Runs the backend's virtual-env Python with whatever arguments you pass.
//   node scripts/py.mjs -m uvicorn main:app --reload
// Windows keeps it in .venv/Scripts/python.exe, Mac/Linux in .venv/bin/python,
// so this little helper lets the same npm script work everywhere (Git Bash too).
import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import path from 'node:path'

const backend = path.resolve(import.meta.dirname, '..', 'backend')
const python = process.platform === 'win32'
  ? path.join(backend, '.venv', 'Scripts', 'python.exe')
  : path.join(backend, '.venv', 'bin', 'python')

if (!existsSync(python)) {
  console.error(`No virtual env found at ${python}\nRun "npm run setup" first.`)
  process.exit(1)
}

const child = spawn(python, process.argv.slice(2), { cwd: backend, stdio: 'inherit' })
child.on('exit', (code) => process.exit(code ?? 0))
