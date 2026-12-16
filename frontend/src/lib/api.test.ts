import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

function mockFetch(body: unknown, status = 200) {
  // A fresh Response per call: a body can only be read once.
  const fn = vi.fn().mockImplementation(() =>
    Promise.resolve(
      new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }),
    ),
  )
  vi.stubGlobal('fetch', fn)
  return fn
}

async function load() {
  vi.resetModules()
  return import('./api')
}

describe('api client', () => {
  beforeEach(() => vi.unstubAllEnvs())
  afterEach(() => vi.unstubAllGlobals())

  it('maps the error envelope to ApiError', async () => {
    mockFetch({ error: { code: 'conflict', message: 'Name taken', details: [1] } }, 409)
    const { api, ApiError } = await load()
    const error = await api.models().catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 409, code: 'conflict', message: 'Name taken', details: [1] })
  })

  it('reports an unreachable backend clearly', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const { api } = await load()
    await expect(api.models()).rejects.toMatchObject({ status: 0, code: 'network_error' })
  })

  it('sends cookies, never an API key, and the CSRF token only on writes', async () => {
    const fetch = mockFetch({})
    const { api, setCsrfToken } = await load()
    setCsrfToken('tok123')
    await api.models()
    expect(fetch.mock.calls[0][1].credentials).toBe('include')
    expect((fetch.mock.calls[0][1].headers as Headers).has('X-API-Key')).toBe(false)
    expect((fetch.mock.calls[0][1].headers as Headers).has('X-CSRF-Token')).toBe(false)
    await api.logout()
    expect((fetch.mock.calls[1][1].headers as Headers).get('X-CSRF-Token')).toBe('tok123')
  })

  it('keeps secrets out of browser-opened links', async () => {
    const { api } = await load()
    expect(api.reportUrl('b1')).toMatch(/\/batches\/b1\/report$/)
    expect(api.retrainDatasetUrl('m1', { batches: 2, recentWeight: 2, importance: true })).not.toMatch(/api_key|token/)
  })

  it('signals a lost session on 401 except during sign-in', async () => {
    mockFetch({ error: { code: 'unauthorized', message: 'Sign in to continue.' } }, 401)
    const seen = vi.fn()
    window.addEventListener('dw:unauthorized', seen)
    const { api } = await load()
    await api.models().catch(() => undefined)
    expect(seen).toHaveBeenCalledTimes(1)
    await api.login('a@b.co', 'x').catch(() => undefined)
    expect(seen).toHaveBeenCalledTimes(1)
    window.removeEventListener('dw:unauthorized', seen)
  })

  it('builds query strings, skipping empty filters', async () => {
    const fetch = mockFetch([])
    const { api } = await load()
    await api.alerts({ status: 'open', modelId: undefined })
    expect(fetch.mock.calls[0][0]).toMatch(/\/alerts\?status=open&limit=100$/)
  })

  it('lets the browser set the multipart boundary for uploads', async () => {
    const fetch = mockFetch({ id: 'b' }, 202)
    const { api } = await load()
    await api.uploadBatch('m1', new File(['a,b\n1,2'], 'x.csv'), { name: 'Mon' })
    const init = fetch.mock.calls[0][1]
    expect(init.body).toBeInstanceOf(FormData)
    expect((init.body as FormData).get('name')).toBe('Mon')
    expect((init.headers as Headers).has('Content-Type')).toBe(false)
  })

  it('encodes column names and compares batches with both ids', async () => {
    const fetch = mockFetch([])
    const { api } = await load()
    await api.columnHistory('m1', 'income (usd)')
    expect(fetch.mock.calls[0][0]).toContain('/columns/income%20(usd)/history')
    await api.compareBatches('m1', 'a', 'b')
    expect(fetch.mock.calls[1][0]).toMatch(/compare\?batch_a=a&batch_b=b$/)
  })

  it('returns undefined for 204 responses', async () => {
    mockFetch(null, 204)
    const { api } = await load()
    await expect(api.deleteAlertRule('r1')).resolves.toBeUndefined()
  })
})
