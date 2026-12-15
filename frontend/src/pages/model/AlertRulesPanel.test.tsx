import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AlertRulesPanel } from './AlertRulesPanel'
import { parseTags } from './EditModelDialog'

const rule = {
  id: 'r1',
  model_id: 'm1',
  name: 'Critical feature drift',
  metric: 'max_feature_psi',
  operator: 'gt',
  threshold: 0.25,
  severity: 'critical',
  enabled: true,
  created_at: '2026-01-01T00:00:00Z',
}

function setup() {
  const calls: { url: string; method: string; body?: string }[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init: RequestInit = {}) => {
      calls.push({ url, method: init.method ?? 'GET', body: init.body as string | undefined })
      const method = init.method ?? 'GET'
      if (method === 'GET') return new Response(JSON.stringify([rule]), { status: 200 })
      if (method === 'DELETE') return new Response(null, { status: 204 })
      return new Response(JSON.stringify({ ...rule, ...(JSON.parse(String(init.body)) as object) }), { status: 200 })
    }),
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <AlertRulesPanel modelId="m1" task="classification" />
    </QueryClientProvider>,
  )
  return calls
}

describe('AlertRulesPanel', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('lists rules and saves an edited threshold on blur', async () => {
    const calls = setup()
    const input = await screen.findByLabelText('Threshold for Critical feature drift')
    await userEvent.clear(input)
    await userEvent.type(input, '0.4')
    await userEvent.tab()
    await waitFor(() => expect(calls.some((c) => c.method === 'PATCH')).toBe(true))
    const patch = calls.find((c) => c.method === 'PATCH')!
    expect(patch.url).toContain('/alert-rules/r1')
    expect(JSON.parse(patch.body!)).toEqual({ threshold: 0.4 })
  })

  it('ignores an invalid threshold and restores the old value', async () => {
    const calls = setup()
    const input = (await screen.findByLabelText('Threshold for Critical feature drift')) as HTMLInputElement
    await userEvent.clear(input)
    await userEvent.type(input, 'abc')
    await userEvent.tab()
    expect(input.value).toBe('0.25')
    expect(calls.some((c) => c.method === 'PATCH')).toBe(false)
  })

  it('creates a rule with a sensible default for performance metrics', async () => {
    const calls = setup()
    await screen.findByText('Critical feature drift')
    await userEvent.selectOptions(screen.getByLabelText('Metric'), 'accuracy')
    expect(screen.getByLabelText('Is')).toHaveValue('lt') // a drop in accuracy is the bad direction
    await userEvent.clear(screen.getByLabelText('Threshold'))
    await userEvent.type(screen.getByLabelText('Threshold'), '0.8')
    await userEvent.click(screen.getByRole('button', { name: /add rule/i }))
    await waitFor(() => expect(calls.some((c) => c.method === 'POST')).toBe(true))
    expect(JSON.parse(calls.find((c) => c.method === 'POST')!.body!)).toMatchObject({
      metric: 'accuracy',
      operator: 'lt',
      threshold: 0.8,
      name: 'Accuracy < 0.8',
    })
  })

  it('deletes a rule', async () => {
    const calls = setup()
    await userEvent.click(await screen.findByRole('button', { name: /delete rule critical feature drift/i }))
    await waitFor(() => expect(calls.some((c) => c.method === 'DELETE')).toBe(true))
  })
})

describe('parseTags', () => {
  it('trims, de-duplicates and drops empties', () => {
    expect(parseTags(' a, b ,a,, c ')).toEqual(['a', 'b', 'c'])
    expect(parseTags('')).toEqual([])
  })
})
