import type { ReactNode } from "react";

type ButtonProps = {
  onClick: () => void;
  children: ReactNode;
  isQuiet?: boolean;
};

export function Button({ onClick, children, isQuiet }: ButtonProps) {
  return (
    <button
      type="button"
      className={isQuiet ? "quiet" : undefined}
      onClick={onClick}
    >
      {children}
    </button>
  );
}
