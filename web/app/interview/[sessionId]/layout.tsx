import { Suspense } from "react";
import { SessionProvider } from "@/components/interview/SessionProvider";

async function WithSession({ params, children }: { params: Promise<{ sessionId: string }>; children: React.ReactNode }) {
  const { sessionId } = await params;
  return <SessionProvider sessionId={sessionId}>{children}</SessionProvider>;
}

// The session id is only known at request time, so it is read inside Suspense
// (Cache Components requires dynamic data to sit behind a boundary).
export default function InterviewLayout({ children, params }: LayoutProps<"/interview/[sessionId]">) {
  return (
    <Suspense fallback={<div className="p-8 text-muted">Loading interview…</div>}>
      <WithSession params={params}>{children}</WithSession>
    </Suspense>
  );
}
