import { describe, expect, it } from 'vitest'
import { mapEventType, normalizeSeverity } from '../services/eventType'

describe('Shared event normalization', () => {
  it('keeps the reported category when the subtype adds no information', () => {
    expect(mapEventType('other', 'geopolitical')).toBe('geopolitical')
    expect(mapEventType('military_conflict', 'geopolitical')).toBe('military')
    expect(mapEventType('trade_policy', 'regulatory')).toBe('trade')
    expect(mapEventType(null, 'unrecognized')).toBe('other')
  })

  it('preserves missing severity and bounds reported values', () => {
    expect(normalizeSeverity(' ')).toBeNull()
    expect(normalizeSeverity('high')).toBe(8)
    expect(normalizeSeverity(100)).toBe(10)
  })
})
