export function Logo() {
  return (
    <div className="flex items-center gap-2.5">
      <svg width="24" height="24" viewBox="0 0 32 32" aria-hidden>
        <rect width="32" height="32" rx="9" fill="#18181B" />
        <path
          d="M5 19c3.5 0 3.5-6 7-6s3.5 6 7 6 3.5-6 8-6"
          fill="none"
          stroke="#A5B4FC"
          strokeWidth="2.4"
          strokeLinecap="round"
        />
      </svg>
      <span className="text-[15px] font-semibold tracking-display text-ink">DriftWatch</span>
    </div>
  )
}
