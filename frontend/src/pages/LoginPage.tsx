import { Lock } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import { Logo } from '@/components/layout/Logo'
import { Button } from '@/components/ui/Button'
import { useAuth } from '@/lib/auth'

import { fieldInputClass } from './model/DialogShell'

export default function LoginPage() {
  const { signIn } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await signIn(email, password)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not sign in.')
      setPassword('')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="relative isolate grid min-h-screen place-items-center px-5">
      <div
        aria-hidden
        className="pointer-events-none fixed inset-0 -z-10"
        style={{
          background:
            'radial-gradient(60vw 50vw at 12% 8%, rgba(196,181,253,.35), transparent 60%), radial-gradient(50vw 45vw at 90% 12%, rgba(253,186,140,.30), transparent 60%), radial-gradient(60vw 50vw at 50% 100%, rgba(147,197,253,.32), transparent 60%)',
        }}
      />
      <form onSubmit={submit} className="dw-card w-full max-w-sm space-y-5 p-8" aria-labelledby="login-title">
        <Logo />
        <div>
          <h1 id="login-title" className="text-2xl font-semibold tracking-hero text-ink">
            Sign in
          </h1>
          <p className="mt-1 text-xs text-ink-muted">Access is by invitation. Ask an admin for an account.</p>
        </div>
        <label className="block text-xs text-ink-muted">
          Email
          <input
            type="email"
            required
            autoComplete="username"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className={fieldInputClass}
          />
        </label>
        <label className="block text-xs text-ink-muted">
          Password
          <input
            type="password"
            required
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={fieldInputClass}
          />
        </label>
        {error && (
          <p role="alert" className="rounded-lg border border-signal-crimson/30 bg-signal-crimson/5 px-3 py-2 text-xs text-signal-crimson">
            {error}
          </p>
        )}
        <Button type="submit" variant="primary" className="h-11 w-full" disabled={busy || !email || !password}>
          <Lock className="mr-2 h-3.5 w-3.5" aria-hidden />
          {busy ? 'Signing in…' : 'Sign in'}
        </Button>
      </form>
    </div>
  )
}
