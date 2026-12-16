import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Trash2, UserPlus } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Navigate } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card, CardBody, CardHeader } from '@/components/ui/Card'
import { PageHeader } from '@/components/ui/PageHeader'
import { Segmented } from '@/components/ui/Segmented'
import { api } from '@/lib/api'
import { cn } from '@/lib/cn'
import { useAuth } from '@/lib/auth'
import type { Role } from '@/types/api'

import { fieldInputClass } from './model/DialogShell'

const ROLES: Role[] = ['viewer', 'editor', 'admin']
const ROLE_HELP: Record<Role, string> = {
  viewer: 'read dashboards',
  editor: 'upload data, edit, trigger retrains',
  admin: 'everything, plus users and audit',
}

function Users() {
  const client = useQueryClient()
  const { user: me } = useAuth()
  const users = useQuery({ queryKey: ['admin', 'users'], queryFn: api.users })
  const [form, setForm] = useState({ email: '', password: '', role: 'viewer' as Role })
  const refresh = () => client.invalidateQueries({ queryKey: ['admin', 'users'] })

  const create = useMutation({
    mutationFn: () => api.createUser(form),
    onSuccess: () => {
      setForm({ email: '', password: '', role: 'viewer' })
      refresh()
    },
  })
  const update = useMutation({
    mutationFn: (v: { id: string; role?: Role; is_active?: boolean }) => api.updateUser(v.id, v),
    onSuccess: refresh,
  })
  const remove = useMutation({ mutationFn: api.deleteUser, onSuccess: refresh })
  const err = (create.error ?? update.error ?? remove.error) as Error | null

  return (
    <div className="grid gap-5 lg:grid-cols-[1.4fr_1fr]">
      <Card>
        <CardHeader title="Users" description="Accounts can only be created here; there is no public sign-up." />
        <CardBody className="space-y-2">
          {users.data?.map((u) => (
            <div key={u.id} className="flex flex-wrap items-center gap-3 rounded-xl border border-hairline bg-white/60 px-4 py-3 text-xs">
              <div className="min-w-0 flex-1">
                <p className="truncate text-[13px] text-ink">{u.email}</p>
                <p className="text-ink-muted">
                  {u.last_login_at ? `last sign-in ${new Date(u.last_login_at).toLocaleString()}` : 'never signed in'}
                  {!u.is_active && ' · deactivated'}
                </p>
              </div>
              <select
                aria-label={`Role for ${u.email}`}
                value={u.role}
                disabled={u.id === me?.id}
                onChange={(e) => update.mutate({ id: u.id, role: e.target.value as Role })}
                className={cn(fieldInputClass, '!mt-0 !w-28')}
              >
                {ROLES.map((r) => (
                  <option key={r}>{r}</option>
                ))}
              </select>
              <Button disabled={u.id === me?.id} onClick={() => update.mutate({ id: u.id, is_active: !u.is_active })}>
                {u.is_active ? 'Deactivate' : 'Activate'}
              </Button>
              <button
                type="button"
                aria-label={`Delete ${u.email}`}
                disabled={u.id === me?.id}
                onClick={() => window.confirm(`Delete ${u.email}? Their audit history is anonymised.`) && remove.mutate(u.id)}
                className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-hairline text-ink-muted hover:text-signal-crimson disabled:opacity-30"
              >
                <Trash2 className="h-3.5 w-3.5" aria-hidden />
              </button>
            </div>
          ))}
        </CardBody>
      </Card>

      <Card className="self-start">
        <CardHeader title="Invite a user" />
        <form
          className="space-y-4 px-5 pb-5 pt-4"
          onSubmit={(e: FormEvent) => {
            e.preventDefault()
            create.mutate()
          }}
        >
          <label className="block text-xs text-ink-muted">
            Email
            <input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className={fieldInputClass} />
          </label>
          <label className="block text-xs text-ink-muted">
            Temporary password
            <input type="password" required minLength={12} autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className={fieldInputClass} />
          </label>
          <label className="block text-xs text-ink-muted">
            Role: <span className="text-ink">{ROLE_HELP[form.role]}</span>
            <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })} className={fieldInputClass}>
              {ROLES.map((r) => (
                <option key={r}>{r}</option>
              ))}
            </select>
          </label>
          {err && <p role="alert" className="text-xs text-signal-crimson">{err.message}</p>}
          <Button type="submit" variant="primary" disabled={create.isPending}>
            <UserPlus className="mr-2 h-3.5 w-3.5" aria-hidden />
            Create user
          </Button>
        </form>
      </Card>
    </div>
  )
}

function Audit() {
  const events = useQuery({ queryKey: ['admin', 'audit'], queryFn: () => api.audit(200), refetchInterval: 15_000 })
  return (
    <Card>
      <CardHeader title="Audit log" description="Who did what. Request contents and data values are never recorded." />
      <CardBody className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="text-ink-muted">
            <tr>
              {['When', 'Who', 'Action', 'Resource', 'Result', 'IP'].map((h) => (
                <th key={h} className="pb-2 pr-4 font-normal">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="font-mono text-2xs">
            {events.data?.map((e) => (
              <tr key={e.id} className="border-t border-hairline">
                <td className="py-1.5 pr-4 whitespace-nowrap">{new Date(e.at).toLocaleString()}</td>
                <td className="pr-4">{e.email ?? '—'}</td>
                <td className="pr-4">{e.action}</td>
                <td className="pr-4">{e.resource ?? '—'}</td>
                <td className={e.outcome === 'ok' ? 'pr-4 text-signal-emerald' : 'pr-4 text-signal-crimson'}>{e.outcome}</td>
                <td>{e.ip ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </CardBody>
    </Card>
  )
}

export default function AdminPage() {
  const { can } = useAuth()
  const [tab, setTab] = useState<'users' | 'audit'>('users')
  if (!can('admin')) return <Navigate to="/" replace />
  return (
    <>
      <PageHeader title="Administration" description="Manage who can see and change what, and review activity." />
      <div className="mb-4">
        <Segmented
          label="Admin view"
          value={tab}
          onChange={setTab}
          options={[
            { value: 'users', label: 'Users' },
            { value: 'audit', label: 'Audit log' },
          ]}
        />
      </div>
      {tab === 'users' ? <Users /> : <Audit />}
    </>
  )
}
