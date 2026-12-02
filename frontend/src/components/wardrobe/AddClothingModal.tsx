import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type FormEvent,
} from "react";
import { Heart, ImagePlus, X } from "lucide-react";
import { useTranslation } from "react-i18next";

import { translateCategoryLabel, translateLabel } from "../../i18n/labels";

import type { Category } from "../../types/category";
import type { ClothingItem, ClothingItemPayload } from "../../types/clothingItem";
import { analysisStillRunning } from "../../services/backgroundAnalysis";
import { resolveMediaUrl } from "../../utils/imageUrl";
import { prepareGarmentImage } from "../../utils/prepareGarmentImage";
import { ClassifyingStatus } from "./ClassifyingStatus";
import { pendingClassificationCategoryId, UNCLASSIFIED_SLUG } from "./garmentTaxonomy";
import { normalizeOptional, occasionOptions, seasonOptions } from "./wardrobeOptions";
import styles from "./AddClothingModal.module.css";

interface AddClothingModalProps {
  categories: Category[];
  initialItem?: ClothingItem | null;
  initialImageFile?: File | null;
  isOpen: boolean;
  isSaving: boolean;
  submitError?: string | null;
  onClose: () => void;
  onSubmit: (payload: ClothingItemPayload, imageFile: File | null) => Promise<void>;
  onReanalyze?: (item: ClothingItem) => Promise<void>;
}

interface FormState {
  brand: string;
  categoryId: string;
  color: string;
  imagePath: string;
  isFavorite: boolean;
  name: string;
  notes: string;
  occasion: string;
  season: string;
}

interface FormErrors {
  categoryId?: string;
  name?: string;
}

const emptyForm: FormState = {
  brand: "",
  categoryId: "",
  color: "",
  imagePath: "",
  isFavorite: false,
  name: "",
  notes: "",
  occasion: "",
  season: "",
};

function formFromItem(item: ClothingItem | null | undefined): FormState {
  if (!item) {
    return emptyForm;
  }

  return {
    brand: item.brand ?? "",
    categoryId: item.category_id,
    color: item.color ?? "",
    imagePath: item.image_path ?? "",
    isFavorite: item.is_favorite,
    name: item.name,
    notes: item.notes ?? "",
    occasion: item.occasion ?? "",
    season: item.season ?? "",
  };
}

export function AddClothingModal({
  categories,
  initialItem,
  initialImageFile,
  isOpen,
  isSaving,
  submitError,
  onClose,
  onSubmit,
  onReanalyze,
}: AddClothingModalProps) {
  const { t } = useTranslation();
  const [form, setForm] = useState<FormState>(emptyForm);
  const [errors, setErrors] = useState<FormErrors>({});
  const [droppedImageName, setDroppedImageName] = useState("");
  const [selectedImageFile, setSelectedImageFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [manualMode, setManualMode] = useState(Boolean(initialItem));
  const firstFieldRef = useRef<HTMLInputElement | null>(null);

  const isEditing = Boolean(initialItem);
  const classifying = analysisStillRunning(initialItem?.analysis_status);
  const existingImageUrl = useMemo(
    () => resolveMediaUrl(form.imagePath || null),
    [form.imagePath],
  );
  const visiblePreviewUrl = previewUrl ?? existingImageUrl;

  useEffect(() => {
    if (!isOpen) {
      return;
    }

    setForm(formFromItem(initialItem));
    setErrors({});
    setDroppedImageName("");
    setSelectedImageFile(initialImageFile ?? null);
    setPreviewError(null);
    setManualMode(Boolean(initialItem));
    setPreviewUrl(initialImageFile ? URL.createObjectURL(initialImageFile) : null);
    setDroppedImageName(initialImageFile?.name ?? "");
    window.setTimeout(() => firstFieldRef.current?.focus(), 0);
  }, [initialImageFile, initialItem, isOpen]);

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

  useEffect(
    () => () => {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
      }
    },
    [previewUrl],
  );

  if (!isOpen) {
    return null;
  }

  function updateField<Field extends keyof FormState>(
    field: Field,
    value: FormState[Field],
  ): void {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function validate(): FormErrors {
    const nextErrors: FormErrors = {};

    if (!form.name.trim()) {
      nextErrors.name = t("addItem.nameRequired");
    }

    if (!form.categoryId) {
      nextErrors.categoryId = t("addItem.categoryRequired");
    }

    return nextErrors;
  }

  function applyPreviewFile(file: File): void {
    if (!file.type.startsWith("image/")) {
      setPreviewError("Choose a supported image file. HEIC previews may not be supported by this browser.");
      return;
    }

    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
    }

    setDroppedImageName(file.name);
    setPreviewError(null);
    setSelectedImageFile(file);
    setPreviewUrl(URL.createObjectURL(file));
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>): void {
    const [file] = Array.from(event.target.files ?? []);
    if (file) {
      applyPreviewFile(file);
    }
  }

  function handleDrop(event: DragEvent<HTMLLabelElement>): void {
    event.preventDefault();
    const [file] = Array.from(event.dataTransfer.files);
    if (file) {
      applyPreviewFile(file);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    const photoAnalysis = !isEditing && Boolean(selectedImageFile) && !manualMode;
    const nextErrors = photoAnalysis ? {} : validate();
    setErrors(nextErrors);

    if (Object.keys(nextErrors).length > 0) {
      return;
    }

    let imageToUpload = selectedImageFile;
    if (photoAnalysis && selectedImageFile) {
      try {
        imageToUpload = await prepareGarmentImage(selectedImageFile);
      } catch (error) {
        setPreviewError(error instanceof Error ? error.message : "Could not prepare this image.");
        return;
      }
    }

    await onSubmit(
      photoAnalysis ? {
        name: "New item",
        category_id: pendingClassificationCategoryId(categories),
        brand: null,
        color: null,
        image_path: null,
        is_favorite: false,
        notes: null,
        occasion: null,
        season: null,
        size: null,
      } as ClothingItemPayload : {
        brand: normalizeOptional(form.brand),
        category_id: form.categoryId,
        color: normalizeOptional(form.color),
        image_path: normalizeOptional(form.imagePath),
        is_favorite: form.isFavorite,
        name: form.name.trim(),
        notes: normalizeOptional(form.notes),
        occasion: normalizeOptional(form.occasion),
        season: normalizeOptional(form.season),
        size: null,
      },
      photoAnalysis ? imageToUpload : null,
    );
  }

  return (
    <div className={styles.backdrop} role="presentation">
      <section
        aria-labelledby="clothing-modal-title"
        aria-modal="true"
        className={styles.dialog}
        role="dialog"
      >
        <div className={styles.header}>
          <div>
            <span className={styles.kicker}>{isEditing ? t("addItem.refine") : t("addItem.newPiece")}</span>
            <h2 id="clothing-modal-title">
              {isEditing ? "Edit clothing" : "Add clothing"}
            </h2>
          </div>
          <button aria-label={t("common.closeModal")} className={styles.closeButton} onClick={onClose} type="button">
            <X aria-hidden="true" size={20} />
          </button>
        </div>

        <form className={styles.form} noValidate onSubmit={handleSubmit}>
          {classifying ? <ClassifyingStatus /> : null}
          <label
            className={styles.upload}
            onDragOver={(event) => event.preventDefault()}
            onDrop={handleDrop}
          >
            <span className="srOnly">Upload clothing image</span>
            {visiblePreviewUrl ? (
              <img alt="Clothing preview" className={styles.preview} onError={() => setPreviewError("This browser cannot preview this image format (often HEIC). You may still try uploading it, or choose a JPEG or PNG.")} src={visiblePreviewUrl} />
            ) : (
              <span className={styles.uploadPlaceholder}>
                <ImagePlus aria-hidden="true" size={30} />
                <span>Drag image here or browse</span>
              </span>
            )}
            <input accept="image/*" onChange={handleFileChange} type="file" />
          </label>

          {droppedImageName ? (
            <p className={styles.imageNote}>{droppedImageName} selected for preview</p>
          ) : null}
          {previewError ? <p className={styles.error} role="status">{previewError}</p> : null}
          {submitError ? <p className={styles.error} role="alert">{submitError}</p> : null}
          {!isEditing && !selectedImageFile ? <p className={styles.imageNote}>Choose a photo to analyze, or add without a photo.</p> : null}

          {(isEditing || manualMode) ? <>
          <div className={styles.twoColumn}>
            <label className={styles.field}>
              <span>{t("common.name")}</span>
              <input
                aria-invalid={Boolean(errors.name)}
                ref={firstFieldRef}
                onChange={(event) => updateField("name", event.target.value)}
                value={form.name}
              />
              {errors.name ? <span className={styles.error}>{errors.name}</span> : null}
            </label>

            <label className={styles.field}>
              <span>{t("common.category")}</span>
              <select
                aria-invalid={Boolean(errors.categoryId)}
                onChange={(event) => updateField("categoryId", event.target.value)}
                value={form.categoryId}
              >
                <option value="">{t("addItem.selectCategory")}</option>
                {categories.filter((category) => category.slug !== UNCLASSIFIED_SLUG).map((category) => (
                  <option key={category.id} value={category.id}>
                    {translateCategoryLabel(category.name, category.slug)}
                  </option>
                ))}
              </select>
              {errors.categoryId ? (
                <span className={styles.error}>{errors.categoryId}</span>
              ) : null}
              {classifying ? (
                <span className={styles.hint}>{t("addItem.placeholderCategory")}</span>
              ) : null}
            </label>

            <label className={styles.field}>
              <span>{t("common.season")}</span>
              <select
                onChange={(event) => updateField("season", event.target.value)}
                value={form.season}
              >
                <option value="">{t("common.anySeason")}</option>
                {seasonOptions.map((season) => (
                  <option key={season} value={season}>
                    {translateLabel(season)}
                  </option>
                ))}
              </select>
            </label>

            <label className={styles.field}>
              <span>{t("common.occasion")}</span>
              <select
                onChange={(event) => updateField("occasion", event.target.value)}
                value={form.occasion}
              >
                <option value="">{t("common.anyOccasion")}</option>
                {occasionOptions.map((occasion) => (
                  <option key={occasion} value={occasion}>
                    {translateLabel(occasion)}
                  </option>
                ))}
              </select>
            </label>

            <label className={styles.field}>
              <span>{t("common.brand")}</span>
              <input
                onChange={(event) => updateField("brand", event.target.value)}
                value={form.brand}
              />
            </label>

            <label className={styles.field}>
              <span>{t("common.color")}</span>
              <input
                onChange={(event) => updateField("color", event.target.value)}
                placeholder={t("addItem.mainColor")}
                value={form.color}
              />
            </label>
          </div>

          <label className={styles.field}>
            <span>{t("common.notes")}</span>
            <textarea
              onChange={(event) => updateField("notes", event.target.value)}
              rows={4}
              value={form.notes}
            />
          </label>

          <label className={styles.favorite}>
            <input
              checked={form.isFavorite}
              onChange={(event) => updateField("isFavorite", event.target.checked)}
              type="checkbox"
            />
            <Heart aria-hidden="true" size={18} />
            Mark as favorite
          </label>
          </> : null}

          <div className={styles.actions}>
            <button className={styles.secondaryButton} onClick={onClose} type="button">
              Cancel
            </button>
            {isEditing || manualMode ? <button className={styles.primaryButton} disabled={isSaving} type="submit">{isSaving ? t("common.saving") : isEditing ? t("addItem.saveChanges") : t("addItem.addItem")}</button> : null}
            {!isEditing && !manualMode && selectedImageFile ? <button className={styles.primaryButton} disabled={isSaving} type="submit">{isSaving ? t("addItem.preparing") : t("addItem.analyze")}</button> : null}
            {!isEditing && !manualMode ? <button className={styles.secondaryButton} disabled={isSaving} onClick={() => setManualMode(true)} type="button">{t("addItem.addWithout")}</button> : null}
            {manualMode && !isEditing ? <button className={styles.secondaryButton} disabled={isSaving} onClick={() => setManualMode(false)} type="button">Analyze a photo instead</button> : null}
            {isEditing && initialItem && onReanalyze ? <button className={styles.secondaryButton} disabled={isSaving} onClick={() => void onReanalyze(initialItem)} type="button">Reanalyze image</button> : null}
          </div>
        </form>
      </section>
    </div>
  );
}
