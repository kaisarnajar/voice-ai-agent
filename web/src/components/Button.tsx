import type { ReactNode } from "react";

type ButtonProps = {
  onClick: () => void;
  children: ReactNode; // the text inside the button
  isQuiet?: boolean; // for a button that is less important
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
