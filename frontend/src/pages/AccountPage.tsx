import { useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/Button'
import { Card, CardHeader } from '@/components/ui/Card'
import { PageHeader } from '@/components/ui/PageHeader'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'

import { fieldInputClass } from './model/DialogShell'

export default function AccountPage() {
  const { user, role } = useAuth()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setMsg(null)
    try {
      await api.changePassword(current, next)
      setCurrent('')
      setNext('')
      setMsg({ ok: true, text: 'Password changed. Your other sessions were signed out.' })
    } catch (err) {
      setMsg({ ok: false, text: err instanceof Error ? err.message : 'Could not change the password.' })
    }
  }

  return (
    <>
      <PageHeader title="Account" description={user ? `${user.email} · ${role}` : 'Open access (authentication is off)'} />
      {user && (
        <Card className="max-w-md">
          <CardHeader title="Change password" description="12+ characters. A passphrase of several words works well." />
          <form onSubmit={submit} className="space-y-4 px-5 pb-5 pt-4">
            <label className="block text-xs text-ink-muted">
              Current password
              <input type="password" autoComplete="current-password" required value={current} onChange={(e) => setCurrent(e.target.value)} className={fieldInputClass} />
            </label>
            <label className="block text-xs text-ink-muted">
              New password
              <input type="password" autoComplete="new-password" required minLength={12} value={next} onChange={(e) => setNext(e.target.value)} className={fieldInputClass} />
            </label>
            {msg && (
              <p role="status" className={msg.ok ? 'text-xs text-signal-emerald' : 'text-xs text-signal-crimson'}>
                {msg.text}
              </p>
            )}
            <Button type="submit" variant="primary" disabled={!current || next.length < 12}>
              Update password
            </Button>
          </form>
        </Card>
      )}
    </>
  )
}
