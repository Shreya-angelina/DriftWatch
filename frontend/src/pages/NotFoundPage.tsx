import { Link } from 'react-router-dom'

import { PageHeader } from '@/components/ui/PageHeader'

export default function NotFoundPage() {
  return (
    <>
      <PageHeader title="Page not found" description="That route does not exist." />
      <Link to="/" className="text-[13px] text-signal-cyan hover:underline">
        Back to overview
      </Link>
    </>
  )
}
