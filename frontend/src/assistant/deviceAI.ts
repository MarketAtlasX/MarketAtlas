let worker: Worker | null = null

export function closeDeviceAI() {
  worker?.terminate()
  worker = null
}

export function generateAnswer(prompt: string, status: (value: string) => void): Promise<string> {
  return new Promise((resolve, reject) => {
    status('Preparing on-device AI…')
    const engine = worker ??= new Worker(new URL('./device.worker.ts', import.meta.url), { type: 'module' })
    const fail = () => {
      clearTimeout(timer)
      if (engine === worker) closeDeviceAI()
      reject(new Error('Device AI unavailable'))
    }
    const timer = setTimeout(fail, 240000)
    engine.onerror = fail
    engine.onmessage = ({ data }) => {
      if (data.failed) return fail()
      if (data.loading) status('Loading ' + data.loading + '…')
      if (data.ready) status('Writing an answer on this device…')
      if (Number.isFinite(data.progress)) status(`Loading model · ${data.progress}%`)
      if (data.answer) { clearTimeout(timer); resolve(data.answer) }
    }
    engine.postMessage({ prompt })
  })
}
