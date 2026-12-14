import { Card } from "@/components/ui/Card";
import { Button, LinkButton } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { MOCK_EXPERIENCES } from "@/lib/mock/dashboard";

export default function ExperiencesPage() {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Interview experiences</h1>
        <Button variant="secondary" disabled title="Arrives in Phase 7">
          <Icon name="plus" /> Add yours (2 min)
        </Button>
      </div>
      <p className="text-sm text-muted">Community experiences arrive in Phase 7. These are sample cards.</p>
      <div className="space-y-4">
        {MOCK_EXPERIENCES.map((e) => (
          <Card key={e.id} as="article">
            <h2 className="font-semibold">
              {e.company} · {e.role} · {e.month} · {e.onCampus ? "on-campus" : "off-campus"}
            </h2>
            <p className="mt-2 text-sm">
              <span className="text-muted">Rounds:</span> {e.rounds}
            </p>
            <p className="text-sm">
              <span className="text-muted">Topics:</span> {e.topics.join(", ")}
            </p>
            <LinkButton href="/interview/setup" variant="secondary" className="mt-3">
              Practise a similar mock <Icon name="arrowRight" />
            </LinkButton>
          </Card>
        ))}
      </div>
    </div>
  );
}
