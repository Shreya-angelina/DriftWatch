import { PageHeader } from '@/components/ui/PageHeader'
import { Card, CardBody } from '@/components/ui/Card'

interface StagePlaceholderProps {
  title: string
  description: string
  stage: number
  scope: string[]
}

/** Honest scaffolding: a routed page whose feature ships in a later build stage. */
export default function StagePlaceholder({ title, description, stage, scope }: StagePlaceholderProps) {
  return (
    <>
      <PageHeader title={title} description={description} />
      <Card>
        <CardBody className="py-8">
          <p className="font-mono text-2xs uppercase tracking-[0.08em] text-signal-cyan">
            Arrives in stage {stage}
          </p>
          <ul className="mt-4 space-y-2 text-[13px] text-ink-muted">
            {scope.map((item) => (
              <li key={item} className="flex gap-2.5">
                <span aria-hidden className="mt-2 h-px w-3 shrink-0 bg-hairline-strong" />
                {item}
              </li>
            ))}
          </ul>
        </CardBody>
      </Card>
    </>
  )
}
