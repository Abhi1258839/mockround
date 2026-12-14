import { Icon } from "@/components/ui/Icon";

export function MobileNotice({ children }: { children?: React.ReactNode }) {
  return (
    <div className="mx-auto flex max-w-sm flex-col items-center gap-3 px-6 py-16 text-center lg:hidden">
      <Icon name="laptop" size={40} className="text-muted" />
      <p className="font-semibold">The coding round works best on a laptop.</p>
      <p className="text-sm text-muted">Open this link on a laptop to continue. Rounds 2 and 3 work fully on a phone.</p>
      {children}
    </div>
  );
}
