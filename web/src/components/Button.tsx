import type { ReactNode } from "react";
import styles from "./Button.module.css";

type ButtonProps = {
  onClick: () => void;
  children: ReactNode; // the text inside the button
};

export function Button({ onClick, children }: ButtonProps) {
  return (
    <button type="button" className={styles.button} onClick={onClick}>
      {children}
    </button>
  );
}
