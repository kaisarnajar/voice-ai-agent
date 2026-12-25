import type { ReactNode } from "react";
import styles from "./Button.module.css";

type ButtonProps = {
  onClick: () => void;
  children: ReactNode; // the text inside the button
  isQuiet?: boolean; // for a button that is less important
};

export function Button({ onClick, children, isQuiet }: ButtonProps) {
  const look = isQuiet ? `${styles.button} ${styles.quiet}` : styles.button;
  return (
    <button type="button" className={look} onClick={onClick}>
      {children}
    </button>
  );
}
