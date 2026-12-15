import { useState, type FormEvent } from 'react'
import { Lock, ShieldCheck } from 'lucide-react'

import { Logo } from '@/components/layout/Logo'
import { Button } from '@/components/ui/Button'
import { Card, CardBody } from '@/components/ui/Card'
import { ApiError } from '@/lib/api'
import { useAuth } from '@/lib/auth'

export default function LoginPage() {
  const { login, register, allowSelfRegistration } = useAuth()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [consentGiven, setConsentGiven] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      if (mode === 'login') {
        await login(email, password)
      } else {
        await register(email, password, fullName, consentGiven)
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message)
      } else {
        setError('Authentication failed. Please try again.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto flex min-h-[calc(100vh-8rem)] max-w-md flex-col justify-center py-10">
      <div className="mb-6 flex flex-col items-center text-center">
        <Logo />
        <p className="mt-3 text-xs text-ink-muted">
          {mode === 'login'
            ? 'Sign in to access your monitored ML models and drift alerts.'
            : 'Create a DriftWatch account. The first account becomes administrator.'}
        </p>
      </div>

      <Card>
        <CardBody>
          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <div>
                <label className="dw-label block" htmlFor="fullName">
                  Full name
                </label>
                <input
                  id="fullName"
                  type="text"
                  autoComplete="name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Ada Lovelace"
                  className="mt-1.5 w-full rounded-xl border border-hairline bg-white px-3 py-2 text-xs text-ink focus:border-signal-cyan focus:outline-none"
                />
              </div>
            )}

            <div>
              <label className="dw-label block" htmlFor="email">
                Email address
              </label>
              <input
                id="email"
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                className="mt-1.5 w-full rounded-xl border border-hairline bg-white px-3 py-2 text-xs text-ink focus:border-signal-cyan focus:outline-none"
              />
            </div>

            <div>
              <label className="dw-label block" htmlFor="password">
                Password
              </label>
              <input
                id="password"
                type="password"
                required
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                minLength={mode === 'register' ? 12 : 1}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={mode === 'register' ? '12+ chars with upper, lower, digit, symbol' : '••••••••••••'}
                className="mt-1.5 w-full rounded-xl border border-hairline bg-white px-3 py-2 text-xs text-ink focus:border-signal-cyan focus:outline-none"
              />
            </div>

            {mode === 'register' && (
              <label className="flex items-start gap-2 text-2xs text-ink-muted">
                <input
                  type="checkbox"
                  checked={consentGiven}
                  onChange={(e) => setConsentGiven(e.target.checked)}
                  className="mt-0.5 rounded border-hairline"
                />
                <span>
                  I consent to DriftWatch storing my encrypted account profile and audit logs for
                  authentication and model governance.
                </span>
              </label>
            )}

            {error && (
              <div
                role="alert"
                className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700"
              >
                {error}
              </div>
            )}

            <Button type="submit" variant="primary" disabled={submitting} className="w-full justify-center">
              <Lock className="h-3.5 w-3.5" aria-hidden />
              {submitting ? 'Authenticating…' : mode === 'login' ? 'Sign in' : 'Create account'}
            </Button>
          </form>

          {allowSelfRegistration && (
            <div className="mt-4 border-t border-hairline pt-4 text-center text-xs text-ink-muted">
              {mode === 'login' ? (
                <>
                  Need an account?{' '}
                  <button
                    type="button"
                    onClick={() => {
                      setMode('register')
                      setError(null)
                    }}
                    className="font-medium text-ink underline-offset-2 hover:underline"
                  >
                    Register
                  </button>
                </>
              ) : (
                <>
                  Already have an account?{' '}
                  <button
                    type="button"
                    onClick={() => {
                      setMode('login')
                      setError(null)
                    }}
                    className="font-medium text-ink underline-offset-2 hover:underline"
                  >
                    Sign in
                  </button>
                </>
              )}
            </div>
          )}
        </CardBody>
      </Card>

      <p className="mt-4 flex items-center justify-center gap-1.5 text-2xs text-ink-faint">
        <ShieldCheck className="h-3.5 w-3.5" aria-hidden />
        Protected with HttpOnly cookies, CSRF tokens, Argon2id, and encrypted PII.
      </p>
    </div>
  )
}
