import { STATUS_INFO, type Status } from "@/lib/connection";

/** The small label in the top corner. The CSS colours its dot by status. */
export function StatusBadge({ status }: { status: Status }) {
  return (
    <p className="status-badge" data-status={status}>
      {STATUS_INFO[status].label}
    </p>
  );
}
