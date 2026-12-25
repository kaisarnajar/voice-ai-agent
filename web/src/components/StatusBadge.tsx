import { STATUS_LABEL, type Status } from "@/lib/connection";
import styles from "./StatusBadge.module.css";

export function StatusBadge({ status }: { status: Status }) {
  return (
    <p className={styles.badge} data-status={status}>
      {STATUS_LABEL[status]}
    </p>
  );
}
