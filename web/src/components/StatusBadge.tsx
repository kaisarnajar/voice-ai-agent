import { STATUS_INFO, type Status } from "@/lib/connection";

export function StatusBadge({ status }: { status: Status }) {
  return (
    <p className="status-badge" data-status={status}>
      {STATUS_INFO[status].label}
    </p>
  );
}
