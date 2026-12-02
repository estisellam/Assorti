import { useEffect, useId, useState } from "react";

import type { Category } from "../../types/category";
import type { ClothingItemImageCrop } from "../../types/clothingItem";
import { resolveMediaUrl } from "../../utils/imageUrl";
import { BatchUploadService, type BatchItem, type BatchSaveItem } from "../../services/batchUploadService";
import { getApiErrorMessage } from "../../services/http";
import { GarmentPhotoCropper } from "./GarmentPhotoCropper";
import { occasionOptions, seasonOptions } from "./wardrobeOptions";
import styles from "./BatchUploadDialog.module.css";

const TIPS_KEY = "assortie-batch-tips-hidden";

interface DraftItem {
  id: string;
  name: string;
  categoryId: string;
  color: string;
  season: string;
  occasion: string;
  removed: boolean;
  showOriginal: boolean;
  crop: ClothingItemImageCrop | null;
  source: BatchItem;
}

interface BatchUploadDialogProps {
  categories: Category[];
  isOpen: boolean;
  onClose: () => void;
  onSaved: () => void;
  onFallback: (file: File, message: string) => void;
}

export function BatchUploadDialog({
  categories,
  isOpen,
  onClose,
  onSaved,
  onFallback,
}: BatchUploadDialogProps) {
  const titleId = useId();
  const [showTips, setShowTips] = useState(() => localStorage.getItem(TIPS_KEY) !== "1");
  const [hideTipsNextTime, setHideTipsNextTime] = useState(false);
  const [status, setStatus] = useState("Choose a photo of several garments.");
  const [busy, setBusy] = useState(false);
  const [drafts, setDrafts] = useState<DraftItem[] | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [croppingId, setCroppingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) {
      setDrafts(null);
      setJobId(null);
      setBusy(false);
      setError(null);
      setStatus("Choose a photo of several garments.");
      setShowTips(localStorage.getItem(TIPS_KEY) !== "1");
    }
  }, [isOpen]);

  if (!isOpen) {
    return null;
  }

  const visible = (drafts ?? []).filter((item) => !item.removed);
  const cropping = drafts?.find((item) => item.id === croppingId) ?? null;

  async function onFile(file: File | null): Promise<void> {
    if (!file) {
      return;
    }
    setBusy(true);
    setError(null);
    setStatus("Finding items…");
    try {
      let job = await BatchUploadService.start(file);
      while (job.status === "queued" || job.status === "processing") {
        setStatus(job.message || "Finding items…");
        await delay(700);
        job = await BatchUploadService.get(job.id);
      }
      if (job.status === "failed" || job.failure) {
        onFallback(file, job.message);
        onClose();
        return;
      }
      setJobId(job.id);
      setDrafts(job.items.map((item) => toDraft(item, categories)));
      setStatus(job.message);
    } catch (uploadError) {
      setError(getApiErrorMessage(uploadError));
    } finally {
      setBusy(false);
    }
  }

  function continueFromTips(): void {
    if (hideTipsNextTime) {
      localStorage.setItem(TIPS_KEY, "1");
    }
    setShowTips(false);
  }

  function updateDraft(id: string, patch: Partial<DraftItem>): void {
    setDrafts((current) => current?.map((item) => (item.id === id ? { ...item, ...patch } : item)) ?? null);
  }

  async function saveAll(): Promise<void> {
    if (!jobId || !drafts) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const payload: BatchSaveItem[] = drafts.map((item) => ({
        id: item.id,
        name: item.name.trim() || item.source.label,
        category_id: item.categoryId,
        color: item.color.trim() || null,
        season: item.season || null,
        occasion: item.occasion || null,
        removed: item.removed,
        image_crop: item.crop,
      }));
      await BatchUploadService.save(jobId, payload);
      onSaved();
      onClose();
    } catch (saveError) {
      setError(getApiErrorMessage(saveError));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.backdrop}>
      <section aria-labelledby={titleId} aria-modal="true" className={styles.dialog} role="dialog">
        <header className={styles.header}>
          <h2 id={titleId}>Add several items</h2>
          <button className={styles.secondary} onClick={onClose} type="button">
            Close
          </button>
        </header>

        <p aria-live="polite" className={styles.status}>
          {status}
        </p>
        {error ? (
          <p className={styles.error} role="alert">
            {error}
          </p>
        ) : null}

        {showTips ? (
          <div className={styles.tips}>
            <p>Lay the clothes on a plain surface in a colour different from the clothes. Keep them from overlapping, use good light, and include up to 10 items.</p>
            <label className={styles.check}>
              <input
                checked={hideTipsNextTime}
                onChange={(event) => setHideTipsNextTime(event.target.checked)}
                type="checkbox"
              />
              Don't show again
            </label>
            <button className={styles.primary} onClick={continueFromTips} type="button">
              Continue
            </button>
          </div>
        ) : null}

        {!showTips && !drafts ? (
          <label className={styles.file}>
            Choose photo
            <input
              accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
              disabled={busy}
              onChange={(event) => void onFile(event.target.files?.[0] ?? null)}
              type="file"
            />
          </label>
        ) : null}

        {drafts ? (
          <>
            <div className={styles.grid}>
              {drafts.map((item) =>
                item.removed ? null : (
                  <article className={styles.card} key={item.id}>
                    <img
                      alt={altText(item)}
                      src={
                        resolveMediaUrl(item.showOriginal ? item.source.crop_path : item.source.cleaned_path) ??
                        undefined
                      }
                    />
                    <label>
                      Name
                      <input
                        onChange={(event) => updateDraft(item.id, { name: event.target.value })}
                        value={item.name}
                      />
                    </label>
                    <label>
                      Category
                      <select
                        onChange={(event) => updateDraft(item.id, { categoryId: event.target.value })}
                        value={item.categoryId}
                      >
                        {categories.map((category) => (
                          <option key={category.id} value={category.id}>
                            {category.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Colour
                      <input
                        onChange={(event) => updateDraft(item.id, { color: event.target.value })}
                        value={item.color}
                      />
                    </label>
                    <label>
                      Season
                      <select
                        onChange={(event) => updateDraft(item.id, { season: event.target.value })}
                        value={item.season}
                      >
                        <option value="">Any</option>
                        {seasonOptions.map((season) => (
                          <option key={season} value={season}>
                            {season}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Occasion
                      <select
                        onChange={(event) => updateDraft(item.id, { occasion: event.target.value })}
                        value={item.occasion}
                      >
                        <option value="">Any</option>
                        {occasionOptions.map((occasion) => (
                          <option key={occasion} value={occasion}>
                            {occasion}
                          </option>
                        ))}
                      </select>
                    </label>
                    <div className={styles.cardActions}>
                      <button
                        className={styles.secondary}
                        onClick={() => updateDraft(item.id, { showOriginal: !item.showOriginal })}
                        type="button"
                      >
                        {item.showOriginal ? "Show cleaned" : "Show original"}
                      </button>
                      <button className={styles.secondary} onClick={() => setCroppingId(item.id)} type="button">
                        Adjust crop
                      </button>
                      <button
                        className={styles.secondary}
                        onClick={() => updateDraft(item.id, { removed: true })}
                        type="button"
                      >
                        Remove
                      </button>
                    </div>
                  </article>
                ),
              )}
            </div>
            <button className={styles.primary} disabled={busy || visible.length === 0} onClick={() => void saveAll()} type="button">
              Save all ({visible.length})
            </button>
          </>
        ) : null}

        {cropping ? (
          <GarmentPhotoCropper
            imageUrl={resolveMediaUrl(cropping.source.cleaned_path) ?? ""}
            initialCrop={cropping.crop}
            onCancel={() => setCroppingId(null)}
            onSave={(crop) => {
              updateDraft(cropping.id, { crop });
              setCroppingId(null);
            }}
          />
        ) : null}
      </section>
    </div>
  );
}

function toDraft(item: BatchItem, categories: Category[]): DraftItem {
  const hint = (item.category_hint || "").toLowerCase();
  const match = categories.find((category) => category.name.toLowerCase().includes(hint) || category.slug === hint);
  return {
    id: item.id,
    name: item.label,
    categoryId: match?.id ?? categories[0]?.id ?? "",
    color: item.color ?? "",
    season: titleCase(item.season),
    occasion: titleCase(item.occasion),
    removed: false,
    showOriginal: false,
    crop: null,
    source: item,
  };
}

function titleCase(value: string | null): string {
  if (!value) {
    return "";
  }
  return value.charAt(0).toUpperCase() + value.slice(1);
}

function altText(item: DraftItem): string {
  const colour = item.color ? `${item.color} ` : "";
  return `${colour}${item.name}`.trim();
}

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}
