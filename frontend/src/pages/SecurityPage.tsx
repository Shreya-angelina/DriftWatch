import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, KeyRound, LogOut, Shield, Trash2, Users } from 'lucide-react'

import { TopBar } from '@/components/layout/TopBar'
import { Button } from '@/components/ui/Button'
import { Card, CardBody, CardHeader } from '@/components/ui/Card'
import { PageHeader } from '@/components/ui/PageHeader'
import { api, ApiError } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import type { UserRole } from '@/types/api'

export default function SecurityPage() {
  const { user, logout, refreshStatus } = useAuth()
  const queryClient = useQueryClient()

  const [currentPw, setCurrentPw] = useState('')
  const [newPw, setNewPw] = useState('')
  const [pwMsg, setPwMsg] = useState<string | null>(null)

  const [keyName, setKeyName] = useState('')
  const [createdSecret, setCreatedSecret] = useState<string | null>(null)
  const [retentionDays, setRetentionDays] = useState<string>(
    user?.data_retention_days ? String(user.data_retention_days) : '',
  )
  const [feedback, setFeedback] = useState<string | null>(null)

  const keysQuery = useQuery({
    queryKey: ['api-keys'],
    queryFn: api.apiKeys,
    enabled: !!user,
  })

  const auditQuery = useQuery({
    queryKey: ['audit-logs'],
    queryFn: () => api.auditLogs(30),
    enabled: user?.role === 'admin',
  })

  const usersQuery = useQuery({
    queryKey: ['admin-users'],
    queryFn: api.adminUsers,
    enabled: user?.role === 'admin',
  })

  const createKeyMutation = useMutation({
    mutationFn: () => api.createApiKey(keyName, user?.role === 'viewer' ? ['read'] : ['read', 'write']),
    onSuccess: (created) => {
      setCreatedSecret(created.secret_key)
      setKeyName('')
      void queryClient.invalidateQueries({ queryKey: ['api-keys'] })
    },
  })

  const revokeKeyMutation = useMutation({
    mutationFn: (id: string) => api.revokeApiKey(id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['api-keys'] }),
  })

  const updateUserMutation = useMutation({
    mutationFn: ({ id, role, is_active }: { id: string; role?: UserRole; is_active?: boolean }) =>
      api.updateAdminUser(id, { role, is_active }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['admin-users'] }),
  })

  async function handlePasswordChange(e: FormEvent) {
    e.preventDefault()
    setPwMsg(null)
    try {
      await api.changePassword(currentPw, newPw)
      setPwMsg('Password updated. All sessions have been revoked; please sign in again.')
      setCurrentPw('')
      setNewPw('')
      await refreshStatus()
    } catch (err) {
      setPwMsg(err instanceof ApiError ? err.message : 'Failed to update password.')
    }
  }

  async function handleExportData() {
    const exported = await api.privacyExport()
    const blob = new Blob([JSON.stringify(exported, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `driftwatch-privacy-export-${exported.user.id}.json`
    link.click()
    URL.revokeObjectURL(url)
  }

  async function handleSaveRetention(e: FormEvent) {
    e.preventDefault()
    setFeedback(null)
    const days = retentionDays.trim() ? Number(retentionDays) : undefined
    await api.updatePrivacyPreferences({ data_retention_days: days, consent_given: true })
    await refreshStatus()
    setFeedback('Privacy preferences saved.')
  }

  async function handleEraseAccount() {
    if (!window.confirm('Erase and anonymize your account? This action cannot be undone.')) return
    await api.eraseAccount()
    await refreshStatus()
  }

  if (!user) {
    return (
      <>
        <TopBar />
        <PageHeader title="Security & Privacy" description="Sign in to manage account security." />
      </>
    )
  }

  return (
    <>
      <TopBar />
      <div className="space-y-6">
        <PageHeader
          title="Security & Privacy"
          description={`Signed in as ${user.email} · Role: ${user.role.toUpperCase()}`}
          actions={
            <div className="flex items-center gap-2">
              <Button onClick={() => void api.logoutAll().then(() => refreshStatus())}>
                <LogOut className="h-3.5 w-3.5" aria-hidden />
                Sign out all devices
              </Button>
              <Button variant="primary" onClick={() => void logout()}>
                Sign out
              </Button>
            </div>
          }
        />

        <div className="grid gap-6 md:grid-cols-2">
          <Card>
            <CardHeader title="Change Password" description="Uses Argon2id hashing and revokes active sessions." />
            <CardBody>
              <form onSubmit={handlePasswordChange} className="space-y-3">
                <input
                  type="password"
                  required
                  value={currentPw}
                  onChange={(e) => setCurrentPw(e.target.value)}
                  placeholder="Current password"
                  className="w-full rounded-xl border border-hairline bg-white px-3 py-2 text-xs"
                />
                <input
                  type="password"
                  required
                  minLength={12}
                  value={newPw}
                  onChange={(e) => setNewPw(e.target.value)}
                  placeholder="New password (12+ chars, mixed classes)"
                  className="w-full rounded-xl border border-hairline bg-white px-3 py-2 text-xs"
                />
                {pwMsg && <p className="text-xs text-ink-muted">{pwMsg}</p>}
                <Button type="submit" variant="primary">
                  <Shield className="h-3.5 w-3.5" aria-hidden />
                  Update password
                </Button>
              </form>
            </CardBody>
          </Card>

          <Card>
            <CardHeader
              title="Privacy Controls"
              description="Export your personal data, configure retention, or erase your account."
            />
            <CardBody className="space-y-4">
              <form onSubmit={handleSaveRetention} className="flex items-end gap-2">
                <div className="flex-1">
                  <label className="dw-label block" htmlFor="retention">
                    Data retention (days)
                  </label>
                  <input
                    id="retention"
                    type="number"
                    min={1}
                    max={3650}
                    value={retentionDays}
                    onChange={(e) => setRetentionDays(e.target.value)}
                    placeholder="365"
                    className="mt-1 w-full rounded-xl border border-hairline bg-white px-3 py-2 text-xs"
                  />
                </div>
                <Button type="submit">Save</Button>
              </form>
              {feedback && <p className="text-xs text-emerald-700">{feedback}</p>}
              <div className="flex flex-wrap gap-2">
                <Button onClick={() => void handleExportData()}>
                  <Download className="h-3.5 w-3.5" aria-hidden />
                  Export my data (JSON)
                </Button>
                <Button onClick={() => void handleEraseAccount()} className="text-rose-700">
                  <Trash2 className="h-3.5 w-3.5" aria-hidden />
                  Erase account
                </Button>
              </div>
            </CardBody>
          </Card>
        </div>

        <Card>
          <CardHeader
            title="Personal API Keys"
            description="Scoped, revocable keys for automated batch uploads (X-API-Key)."
          />
          <CardBody className="space-y-4">
            <form
              onSubmit={(e) => {
                e.preventDefault()
                if (keyName.trim()) createKeyMutation.mutate()
              }}
              className="flex flex-wrap items-center gap-2"
            >
              <input
                type="text"
                required
                value={keyName}
                onChange={(e) => setKeyName(e.target.value)}
                placeholder="Key label (e.g. CI Pipeline)"
                className="min-w-[220px] flex-1 rounded-xl border border-hairline bg-white px-3 py-2 text-xs"
              />
              <Button type="submit" variant="primary" disabled={createKeyMutation.isPending}>
                <KeyRound className="h-3.5 w-3.5" aria-hidden />
                Generate key
              </Button>
            </form>

            {createdSecret && (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                <p className="font-medium">Copy this secret now — it will not be shown again:</p>
                <code className="mt-1 block break-all font-mono text-2xs">{createdSecret}</code>
              </div>
            )}

            <div className="divide-y divide-hairline">
              {keysQuery.data?.map((k) => (
                <div key={k.id} className="flex items-center justify-between py-2.5 text-xs">
                  <div>
                    <span className="font-medium text-ink">{k.name}</span>{' '}
                    <span className="font-mono text-2xs text-ink-muted">({k.key_prefix}…)</span>
                    <span className="ml-2 text-2xs text-ink-faint">
                      scopes: {k.scopes.join(', ')} {k.revoked_at ? '· REVOKED' : ''}
                    </span>
                  </div>
                  {!k.revoked_at && (
                    <Button onClick={() => revokeKeyMutation.mutate(k.id)}>Revoke</Button>
                  )}
                </div>
              ))}
              {keysQuery.data?.length === 0 && (
                <p className="py-2 text-xs text-ink-muted">No personal API keys created yet.</p>
              )}
            </div>
          </CardBody>
        </Card>

        {user.role === 'admin' && (
          <div className="grid gap-6 md:grid-cols-2">
            <Card>
              <CardHeader title="User Management" description="Manage RBAC roles and account status." />
              <CardBody className="divide-y divide-hairline">
                {usersQuery.data?.map((u) => (
                  <div key={u.id} className="flex items-center justify-between gap-2 py-2.5 text-xs">
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 font-medium text-ink">
                        <Users className="h-3.5 w-3.5 text-ink-faint" aria-hidden />
                        <span className="truncate">{u.email}</span>
                      </div>
                      <div className="text-2xs text-ink-faint">
                        {u.is_active ? 'active' : 'disabled'} · {u.role}
                      </div>
                    </div>
                    {u.id !== user.id && (
                      <div className="flex items-center gap-1.5">
                        <select
                          aria-label={`Role for ${u.email}`}
                          value={u.role}
                          onChange={(e) =>
                            updateUserMutation.mutate({ id: u.id, role: e.target.value as UserRole })
                          }
                          className="rounded-lg border border-hairline bg-white px-2 py-1 text-2xs"
                        >
                          <option value="viewer">viewer</option>
                          <option value="editor">editor</option>
                          <option value="admin">admin</option>
                        </select>
                        <Button
                          onClick={() =>
                            updateUserMutation.mutate({ id: u.id, is_active: !u.is_active })
                          }
                        >
                          {u.is_active ? 'Disable' : 'Enable'}
                        </Button>
                      </div>
                    )}
                  </div>
                ))}
              </CardBody>
            </Card>

            <Card>
              <CardHeader title="Recent Audit Logs" description="Immutable security & access events." />
              <CardBody className="max-h-80 space-y-2 overflow-y-auto">
                {auditQuery.data?.map((entry) => (
                  <div
                    key={entry.id}
                    className="rounded-lg border border-hairline bg-white/70 px-3 py-2 text-2xs"
                  >
                    <div className="flex items-center justify-between font-mono">
                      <span className="font-medium text-ink">{entry.action}</span>
                      <span
                        className={
                          entry.status === 'success'
                            ? 'text-emerald-700'
                            : entry.status === 'denied'
                              ? 'text-rose-700'
                              : 'text-amber-700'
                        }
                      >
                        {entry.status}
                      </span>
                    </div>
                    <div className="mt-0.5 text-ink-faint">
                      {entry.actor_label ?? 'system'} · {entry.ip_address ?? 'local'} ·{' '}
                      {new Date(entry.created_at).toLocaleString()}
                    </div>
                  </div>
                ))}
              </CardBody>
            </Card>
          </div>
        )}
      </div>
    </>
  )
}
