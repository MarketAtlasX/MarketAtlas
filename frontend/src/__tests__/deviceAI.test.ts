import { afterEach, expect, it, vi } from 'vitest'
import { briefAnswer, closeDeviceAI, generateAnswer } from '../assistant/deviceAI'

afterEach(() => {
  closeDeviceAI()
  vi.unstubAllGlobals()
})

it('delivers the question to the worker and handles progress and replies', async () => {
  const postMessage = vi.fn()
  const worker = { postMessage, terminate: vi.fn(), onmessage: vi.fn() }
  vi.stubGlobal('Worker', class { constructor() { return worker } })
  const status = vi.fn()
  const answer = generateAnswer('What is a stock?', status)
  expect(postMessage).toHaveBeenCalledWith({ prompt: 'What is a stock?' })
  worker.onmessage({ data: { progress: 50 } })
  expect(status).toHaveBeenCalledWith('Loading model · 50%')
  worker.onmessage({ data: { answer: 'A share of ownership.' } })
  await expect(answer).resolves.toBe('A share of ownership.')
  const next = generateAnswer('Another question', status)
  worker.onmessage({ data: { failed: true } })
  await expect(next).rejects.toThrow('unavailable')
  expect(worker.terminate).toHaveBeenCalledOnce()
})

it('keeps complete sentences, numbers and short labels without repeating unfinished text', () => {
  const answer = 'The rate is 3.5%. The rate is 3.5%. Demand may change. The next'
  expect(briefAnswer(answer)).toBe('The rate is 3.5%. Demand may change.')
  expect(briefAnswer('No matching stories')).toBe('No matching stories')
})
