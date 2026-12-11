import { Business } from "@/types/business";

const STYLES: Record<Business["website_status"], string> = {
  "Website listed": "border-bone/35 bg-bone/[0.06] text-bone",
  "No website listed": "border-amber-300/30 bg-amber-300/[0.07] text-amber-200",
  Unknown: "border-line-strong bg-white/[0.03] text-mist",
};

const DOTS: Record<Business["website_status"], string> = {
  "Website listed": "bg-bone",
  "No website listed": "bg-amber-300",
  Unknown: "bg-mist",
};

export const WebsiteStatusBadge = ({ status }: { status: Business["website_status"] }) => {
  return (
    <span
      className={`inline-flex shrink-0 items-center gap-1.5 rounded-[2px] border px-2 py-0.5 font-mono text-[9px] uppercase tracking-[0.14em] ${STYLES[status]}`}
    >
      <span className={`h-1 w-1 rounded-full ${DOTS[status]}`} aria-hidden="true" />
      {status}
    </span>
  );
};
