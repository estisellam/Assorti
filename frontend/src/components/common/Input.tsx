import type { InputHTMLAttributes, ReactNode } from "react";

import styles from "./Input.module.css";

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  icon?: ReactNode;
}

export function Input({
  label,
  icon,
  id,
  className,
  ...props
}: InputProps) {
  const classes = [styles.field, className ?? ""].filter(Boolean).join(" ");

  return (
    <label className={classes} htmlFor={id}>
      {label ? <span className={styles.label}>{label}</span> : null}
      <span className={styles.inputWrap}>
        {icon}
        <input className={styles.input} id={id} {...props} />
      </span>
    </label>
  );
}
