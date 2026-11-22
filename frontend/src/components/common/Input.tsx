import type { InputHTMLAttributes, ReactNode } from "react";

import styles from "./Input.module.css";

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  icon?: ReactNode;
  error?: string;
}

export function Input({
  label,
  icon,
  error,
  id,
  className,
  ...props
}: InputProps) {
  const classes = [styles.field, className ?? ""].filter(Boolean).join(" ");
  const errorId = error && id ? `${id}-error` : undefined;

  return (
    <label className={classes} htmlFor={id}>
      {label ? <span className={styles.label}>{label}</span> : null}
      <span className={[styles.inputWrap, error ? styles.inputWrapError : ""].filter(Boolean).join(" ")}>
        {icon}
        <input
          aria-describedby={errorId}
          aria-invalid={error ? true : undefined}
          className={styles.input}
          id={id}
          {...props}
        />
      </span>
      {error ? (
        <span className={styles.error} id={errorId} role="alert">
          {error}
        </span>
      ) : null}
    </label>
  );
}
