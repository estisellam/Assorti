import { Search, SlidersHorizontal } from "lucide-react";

import styles from "./SearchBar.module.css";

interface SearchBarProps {
  value: string;
  onChange: (value: string) => void;
  onFilterClick?: () => void;
}

export function SearchBar({ value, onChange, onFilterClick }: SearchBarProps) {
  return (
    <label className={styles.search}>
      <span className="srOnly">Search your wardrobe</span>
      <Search aria-hidden="true" color="var(--color-text)" size={28} />
      <input
        className={styles.input}
        onChange={(event) => onChange(event.target.value)}
        placeholder="Search your wardrobe..."
        type="search"
        value={value}
      />
      <button
        aria-label="Jump to dashboard filters"
        className={styles.filterButton}
        onClick={onFilterClick}
        type="button"
      >
        <SlidersHorizontal aria-hidden="true" size={25} />
      </button>
    </label>
  );
}
