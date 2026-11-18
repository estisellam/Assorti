import { CalendarDays, RotateCcw } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { Card } from "../common/Card";
import { routes } from "../../routes/paths";
import { WomanOutline } from "./WomanOutline";
import styles from "./RightRail.module.css";

export interface DashboardFiltersState {
  season: string;
  occasion: string;
  favoritesOnly: boolean;
  color: string;
}

interface RightRailProps {
  filters: DashboardFiltersState;
  onChange: (filters: DashboardFiltersState) => void;
  onClear: () => void;
}

const seasonOptions = ["Spring", "Summer", "Autumn", "Winter", "All Season"];
const occasionOptions = [
  "Work",
  "Casual",
  "Evening",
  "Travel",
  "Formal",
  "Weekend",
  "Date Night",
];

const colors = [
  { label: "Black", className: styles.dotBlack },
  { label: "White", className: styles.dotWhite },
  { label: "Gray", className: styles.dotGray },
  { label: "Brown", className: styles.dotBrown },
  { label: "Beige", className: styles.dotBeige },
  { label: "Red", className: styles.dotRed },
  { label: "Orange", className: styles.dotOrange },
  { label: "Yellow", className: styles.dotYellow },
  { label: "Green", className: styles.dotGreen },
  { label: "Blue", className: styles.dotBlue },
  { label: "Navy", className: styles.dotNavy },
  { label: "Purple", className: styles.dotPurple },
  { label: "Pink", className: styles.dotPink },
  { label: "Gold", className: styles.dotGold },
  { label: "Silver", className: styles.dotSilver },
  { label: "Multi-color", className: styles.dotMulti },
];

export function RightRail({ filters, onChange, onClear }: RightRailProps) {
  const navigate = useNavigate();
  const hasActiveFilters =
    Boolean(filters.season) ||
    Boolean(filters.occasion) ||
    filters.favoritesOnly ||
    Boolean(filters.color);

  function updateFilter<Field extends keyof DashboardFiltersState>(
    field: Field,
    value: DashboardFiltersState[Field],
  ): void {
    onChange({ ...filters, [field]: value });
  }

  return (
    <aside className={styles.rail} aria-label="Dashboard side panel">
      <Card className={styles.quote}>
        <WomanOutline />
        <p className={styles.quoteText}>
          <span>Simplicity</span>
          <br />
          is the keynote of all true elegance.
        </p>
        <div className={styles.quoteLine} />
      </Card>

      <Card className={styles.filterCard} id="dashboard-filters">
        <div className={styles.filterHeader}>
          <h3 className={styles.filterTitle}>Filters</h3>
          <button
            aria-label="Clear dashboard filters"
            className={styles.clearButton}
            disabled={!hasActiveFilters}
            onClick={onClear}
            type="button"
          >
            <RotateCcw aria-hidden="true" size={15} />
            Clear
          </button>
        </div>

        <div className={styles.filterList}>
          <label className={styles.field}>
            <span>Season</span>
            <select
              onChange={(event) => updateFilter("season", event.target.value)}
              value={filters.season}
            >
              <option value="">All seasons</option>
              {seasonOptions.map((season) => (
                <option key={season} value={season}>
                  {season}
                </option>
              ))}
            </select>
          </label>

          <label className={styles.field}>
            <span>Occasion</span>
            <select
              onChange={(event) => updateFilter("occasion", event.target.value)}
              value={filters.occasion}
            >
              <option value="">All occasions</option>
              {occasionOptions.map((occasion) => (
                <option key={occasion} value={occasion}>
                  {occasion}
                </option>
              ))}
            </select>
          </label>

          <label className={styles.check}>
            <input
              checked={filters.favoritesOnly}
              onChange={(event) =>
                updateFilter("favoritesOnly", event.target.checked)
              }
              type="checkbox"
            />
            Favorites only
          </label>

          <div className={styles.colorGroup}>
            <span className={styles.groupLabel}>Color</span>
            <div className={styles.colorGrid}>
              {colors.map((color) => {
                const isActive = filters.color === color.label;
                return (
                  <button
                    aria-pressed={isActive}
                    className={[
                      styles.colorButton,
                      isActive ? styles.colorButtonActive : "",
                    ].join(" ")}
                    key={color.label}
                    onClick={() =>
                      updateFilter("color", isActive ? "" : color.label)
                    }
                    title={color.label}
                    type="button"
                  >
                    <span
                      aria-hidden="true"
                      className={[styles.dot, color.className].join(" ")}
                    />
                    <span>{color.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </Card>

      <Card className={styles.calendar}>
        <div className={styles.calendarHeader}>
          <h3 className={styles.calendarTitle}>Upcoming</h3>
          <button
            className={styles.calendarAction}
            onClick={() => navigate(routes.dashboard)}
            type="button"
          >
            <CalendarDays aria-hidden="true" size={15} />
            View calendar
          </button>
        </div>
        <div className={styles.calendarBody}>
          <p>No upcoming wardrobe events.</p>
          <div className={styles.calendarLine} />
        </div>
      </Card>
    </aside>
  );
}
