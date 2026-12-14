"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { formatClock } from "@/lib/interview/flow";

export function RoundHeader({
  title,
  subtitle,
  msLeft,
  onEnd,
  right,
}: {
  title: string;
  subtitle?: string;
  msLeft?: number;
  onEnd?: () => void;
  right?: React.ReactNode;
}) {
  const [confirming, setConfirming] = useState(false);
  const low = msLeft !== undefined && msLeft < 5 * 60_000;
  return (
    <header className="sticky top-0 z-20 border-b border-line bg-card">
      <div className="mx-auto flex max-w-[1400px] flex-wrap items-center gap-x-6 gap-y-1 px-4 py-2">
        <p className="font-heading text-sm font-bold tracking-wide uppercase">{title}</p>
        {subtitle && <p className="text-sm text-muted">{subtitle}</p>}
        {msLeft !== undefined && (
          <p
            className={`ml-auto flex items-center gap-1.5 font-mono text-sm ${low ? "text-warning" : "text-ink"}`}
            aria-live="off"
          >
            <Icon name="clock" size={16} />
            <span>{formatClock(msLeft)}</span>
            <span className="sr-only">left</span>
            <span className="text-muted" aria-hidden="true">
              left
            </span>
          </p>
        )}
        {right}
        {onEnd &&
          (confirming ? (
            <span className="flex items-center gap-2 text-sm">
              End now?
              <Button variant="danger" onClick={onEnd}>
                Yes, end
              </Button>
              <Button variant="ghost" onClick={() => setConfirming(false)}>
                Keep going
              </Button>
            </span>
          ) : (
            <Button variant="secondary" onClick={() => setConfirming(true)} className={msLeft === undefined ? "ml-auto" : ""}>
              End interview
            </Button>
          ))}
      </div>
    </header>
  );
}
