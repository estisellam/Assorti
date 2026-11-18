import styles from "./FullPageLoader.module.css";

interface FullPageLoaderProps {
  label: string;
}

export function FullPageLoader({ label }: FullPageLoaderProps) {
  return (
    <div aria-live="polite" className={styles.loader} role="status">
      <span>{label}</span>
    </div>
  );
}
