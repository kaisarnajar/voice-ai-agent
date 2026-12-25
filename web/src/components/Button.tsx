import type { ComponentProps } from "react";
import styles from "./Button.module.css";

export function Button(props: Omit<ComponentProps<"button">, "className">) {
  return <button type="button" {...props} className={styles.button} />;
}
