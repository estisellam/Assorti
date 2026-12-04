import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
} from "react";
import { Heart, X } from "lucide-react";

import type { Category } from "../../types/category";
import type { ClothingItem } from "../../types/clothingItem";
import type { Outfit, OutfitPayload } from "../../types/outfit";
import { ClothingSelector } from "./ClothingSelector";
import {
  normalizeOptional,
  outfitOccasionOptions,
  outfitSeasonOptions,
} from "./outfitOptions";
import { OutfitPreview } from "./OutfitPreview";
import styles from "./CreateOutfitModal.module.css";
import { useTranslation } from "react-i18next";

interface CreateOutfitModalProps {
  categories: Category[];
  clothingItems: ClothingItem[];
  initialOutfit?: Outfit | null;
  isOpen: boolean;
  isSaving: boolean;
  onClose: () => void;
  onSubmit: (payload: OutfitPayload, selectedItems: ClothingItem[]) => Promise<void>;
}

interface FormState {
  isFavorite: boolean;
  name: string;
  notes: string;
  occasion: string;
  season: string;
}

const emptyForm: FormState = {
  isFavorite: false,
  name: "",
  notes: "",
  occasion: "",
  season: "",
};

function getInitialForm(outfit: Outfit | null | undefined): FormState {
  if (!outfit) {
    return emptyForm;
  }

  return {
    isFavorite: outfit.is_favorite,
    name: outfit.name,
    notes: outfit.description ?? "",
    occasion: outfit.occasion ?? "",
    season: outfit.season ?? "",
  };
}

export function CreateOutfitModal({
  categories,
  clothingItems,
  initialOutfit,
  isOpen,
  isSaving,
  onClose,
  onSubmit,
}: CreateOutfitModalProps) {
  const { t } = useTranslation();
  const [form, setForm] = useState<FormState>(emptyForm);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [nameError, setNameError] = useState("");
  const firstFieldRef = useRef<HTMLInputElement | null>(null);
  const isEditing = Boolean(initialOutfit);

  const selectedItems = useMemo(
    () =>
      selectedIds
        .map((id) => clothingItems.find((item) => item.id === id))
        .filter((item): item is ClothingItem => Boolean(item)),
    [clothingItems, selectedIds],
  );

  useEffect(() => {
    if (!isOpen) {
      return;
    }

    setForm(getInitialForm(initialOutfit));
    setSelectedIds(initialOutfit?.clothing_items.map((item) => item.id) ?? []);
    setNameError("");
    window.setTimeout(() => firstFieldRef.current?.focus(), 0);
  }, [initialOutfit, isOpen]);

  useEffect(() => {
    if (!isOpen) {
      return undefined;
    }

    function handleKeyDown(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        onClose();
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) {
    return null;
  }

  function updateField<Field extends keyof FormState>(
    field: Field,
    value: FormState[Field],
  ): void {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function toggleItem(item: ClothingItem): void {
    setSelectedIds((current) =>
      current.includes(item.id)
        ? current.filter((itemId) => itemId !== item.id)
        : [...current, item.id],
    );
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();

    if (!form.name.trim()) {
      setNameError(t("ui.nameRequired"));
      return;
    }

    setNameError("");
    await onSubmit(
      {
        description: normalizeOptional(form.notes),
        image_path:
          selectedItems.find((item) => item.image_path)?.image_path ??
          initialOutfit?.image_path ??
          null,
        is_favorite: form.isFavorite,
        name: form.name.trim(),
        occasion: normalizeOptional(form.occasion),
        season: normalizeOptional(form.season),
      },
      selectedItems,
    );
  }

  return (
    <div className={styles.backdrop} role="presentation">
      <section
        aria-labelledby="outfit-modal-title"
        aria-modal="true"
        className={styles.dialog}
        role="dialog"
      >
        <div className={styles.header}>
          <div>
            <span className={styles.kicker}>{isEditing ? "Refine" : "Compose"}</span>
            <h2 id="outfit-modal-title">
              {isEditing ? t("ui.editOutfit") : t("ui.createOutfit")}
            </h2>
          </div>
          <button
            aria-label={t("ui.closeModal")}
            className={styles.closeButton}
            onClick={onClose}
            type="button"
          >
            <X aria-hidden="true" size={20} />
          </button>
        </div>

        <form className={styles.form} noValidate onSubmit={handleSubmit}>
          <div className={styles.details}>
            <label className={styles.field}>
              <span>Name</span>
              <input
                aria-invalid={Boolean(nameError)}
                onChange={(event) => updateField("name", event.target.value)}
                ref={firstFieldRef}
                value={form.name}
              />
              {nameError ? <span className={styles.error}>{nameError}</span> : null}
            </label>

            <label className={styles.field}>
              <span>Occasion</span>
              <select
                onChange={(event) => updateField("occasion", event.target.value)}
                value={form.occasion}
              >
                <option value="">{t("ui.anyOccasion")}</option>
                {outfitOccasionOptions.map((occasion) => (
                  <option key={occasion} value={occasion}>
                    {occasion}
                  </option>
                ))}
              </select>
            </label>

            <label className={styles.field}>
              <span>Season</span>
              <select
                onChange={(event) => updateField("season", event.target.value)}
                value={form.season}
              >
                <option value="">{t("ui.anySeason")}</option>
                {outfitSeasonOptions.map((season) => (
                  <option key={season} value={season}>
                    {season}
                  </option>
                ))}
              </select>
            </label>

            <label className={styles.favorite}>
              <input
                checked={form.isFavorite}
                onChange={(event) => updateField("isFavorite", event.target.checked)}
                type="checkbox"
              />
              <Heart aria-hidden="true" size={18} />
              Favorite
            </label>

            <label className={styles.field}>
              <span>Notes</span>
              <textarea
                onChange={(event) => updateField("notes", event.target.value)}
                rows={4}
                value={form.notes}
              />
            </label>
          </div>

          <div className={styles.builder}>
            <ClothingSelector
              categories={categories}
              clothingItems={clothingItems}
              onToggle={toggleItem}
              selectedIds={selectedIds}
            />
            <OutfitPreview
              onRemove={(itemId) =>
                setSelectedIds((current) => current.filter((id) => id !== itemId))
              }
              selectedItems={selectedItems}
            />
          </div>

          <div className={styles.actions}>
            <button className={styles.secondaryButton} onClick={onClose} type="button">
              Cancel
            </button>
            <button className={styles.primaryButton} disabled={isSaving} type="submit">
              {isSaving ? t("ui.saving") : isEditing ? t("ui.saveChanges") : t("ui.createOutfit")}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
