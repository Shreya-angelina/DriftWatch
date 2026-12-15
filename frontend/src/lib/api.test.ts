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

  it('omits the API key header unless configured', async () => {
    const fetch = mockFetch([])
    const { api } = await load()
    await api.models()
    expect((fetch.mock.calls[0][1].headers as Headers).has('X-API-Key')).toBe(false)
  })

  it('sends X-API-Key and appends it to browser-opened links when configured', async () => {
    vi.stubEnv('VITE_API_KEY', 's3 cret')
    const fetch = mockFetch([])
    const { api } = await load()
    await api.models()
    expect((fetch.mock.calls[0][1].headers as Headers).get('X-API-Key')).toBe('s3 cret')
    expect(api.reportUrl('b1')).toMatch(/\/batches\/b1\/report\?api_key=s3%20cret$/)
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

  it('attaches X-CSRF-Token on mutating requests when dw_csrf_token cookie is present', async () => {
    document.cookie = 'dw_csrf_token=csrf-abc-123; path=/'
    const fetch = mockFetch({ id: 'm1' }, 201)
    const { api } = await load()
    await api.deleteModel('m1')
    const init = fetch.mock.calls[0][1]
    expect(init.credentials).toBe('include')
    expect((init.headers as Headers).get('X-CSRF-Token')).toBe('csrf-abc-123')
    document.cookie = 'dw_csrf_token=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/'
  })
})
