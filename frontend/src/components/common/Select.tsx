import { ChevronDown } from "lucide-react";
import type { ReactNode, SelectHTMLAttributes } from "react";

import styles from "./Select.module.css";

interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  error?: string;
  children: ReactNode;
}

export function Select({
  label,
  error,
  id,
  className,
  children,
  ...props
}: SelectProps) {
  const classes = [styles.field, className ?? ""].filter(Boolean).join(" ");
  const errorId = error && id ? `${id}-error` : undefined;

  return (
    <label className={classes} htmlFor={id}>
      {label ? <span className={styles.label}>{label}</span> : null}
      <span className={[styles.selectWrap, error ? styles.selectWrapError : ""].filter(Boolean).join(" ")}>
        <select
          aria-describedby={errorId}
          aria-invalid={error ? true : undefined}
          className={styles.select}
          id={id}
          {...props}
        >
          {children}
        </select>
        <ChevronDown aria-hidden="true" className={styles.chevron} size={16} />
      </span>
      {error ? (
        <span className={styles.error} id={errorId} role="alert">
          {error}
        </span>
      ) : null}
    </label>
  );
}
