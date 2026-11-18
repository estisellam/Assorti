import styles from "./SuggestionChip.module.css";

interface SuggestionChipProps {
  children: string;
  onClick: (value: string) => void;
}

export function SuggestionChip({ children, onClick }: SuggestionChipProps) {
  return (
    <button className={styles.chip} onClick={() => onClick(children)} type="button">
      {children}
    </button>
  );
}
