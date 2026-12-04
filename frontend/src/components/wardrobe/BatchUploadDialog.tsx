import { useEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { translateCategoryLabel } from "../../i18n/labels";

import type { Category } from "../../types/category";
import type { ClothingItemImageCrop } from "../../types/clothingItem";
import { resolveMediaUrl } from "../../utils/imageUrl";
import { batchStillRunning, clearBatchJob, readBackgroundWork, subscribeBackgroundWork, trackBatchJob } from "../../services/backgroundAnalysis";
import { BatchUploadService, type BatchItem, type BatchJob, type BatchSaveItem } from "../../services/batchUploadService";
import { getApiErrorMessage } from "../../services/http";
import { GarmentPhotoCropper } from "./GarmentPhotoCropper";
import { pendingClassificationCategoryId } from "./garmentTaxonomy";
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
  const { t } = useTranslation();
  const titleId = useId();
  const [showTips, setShowTips] = useState(() => localStorage.getItem(TIPS_KEY) !== "1");
  const [hideTipsNextTime, setHideTipsNextTime] = useState(false);
  const [status, setStatus] = useState(t("batch.choose"));
  const [busy, setBusy] = useState(false);
  const [drafts, setDrafts] = useState<DraftItem[] | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [croppingId, setCroppingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const openRef = useRef(isOpen);
  const categoriesRef = useRef(categories);
  openRef.current = isOpen;
  categoriesRef.current = categories;

  useEffect(() => {
    if (!isOpen) {
      setDrafts(null);
      setJobId(null);
      setBusy(false);
      setError(null);
      setStatus(t("batch.choose"));
      setShowTips(localStorage.getItem(TIPS_KEY) !== "1");
      return;
    }

    const saved = readBackgroundWork().batchJob;
    if (!saved) {
      return;
    }
    if (saved.status === "ready" && saved.items.length > 0) {
      setJobId(saved.id);
      setDrafts(saved.items.map((item) => toDraft(item, categoriesRef.current)));
      setShowTips(false);
      setBusy(false);
      setStatus(saved.message);
      return;
    }
    if (saved.status === "queued" || saved.status === "processing") {
      setJobId(saved.id);
      setShowTips(false);
      setBusy(true);
      setStatus(saved.message || t("batch.finding"));
    }

    return subscribeBackgroundWork(() => {
      const latest = readBackgroundWork().batchJob;
      if (!openRef.current || !latest) {
        return;
      }
      if (latest.status === "ready" && latest.items.length > 0) {
        setJobId(latest.id);
        setDrafts(latest.items.map((item) => toDraft(item, categoriesRef.current)));
        setShowTips(false);
        setBusy(false);
        setStatus(latest.message);
        return;
      }
      if (latest.status === "queued" || latest.status === "processing") {
        setStatus(latest.message || t("batch.finding"));
      }
    });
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
    setStatus(t("batch.finding"));
    try {
      let job = await BatchUploadService.start(file);
      trackBatchJob(job);
      while (batchStillRunning(job.status)) {
        if (!openRef.current) {
          return;
        }
        trackBatchJob(job);
        setStatus(job.message || t("batch.finding"));
        await delay(700);
        if (!openRef.current) {
          return;
        }
        job = await BatchUploadService.get(job.id);
      }
      trackBatchJob(job);
      if (!openRef.current) {
        return;
      }
      if (job.status === "failed" || job.failure) {
        clearBatchJob();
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
      clearBatchJob();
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
          <h2 id={titleId}>{t("batch.title")}</h2>
          <button className={styles.secondary} onClick={onClose} type="button">
            {t("common.close")}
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
            <p>{t("onboarding.note")} {t("batch.choose")}</p>
            <label className={styles.check}>
              <input
                checked={hideTipsNextTime}
                onChange={(event) => setHideTipsNextTime(event.target.checked)}
                type="checkbox"
              />
              {t("batch.dontShow")}
            </label>
            <button className={styles.primary} onClick={continueFromTips} type="button">
              {t("common.continue")}
            </button>
          </div>
        ) : null}

        {!showTips && !drafts ? (
          <label className={styles.file}>
            {t("batch.choosePhoto")}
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
                      {t("batch.name")}
                      <input
                        onChange={(event) => updateDraft(item.id, { name: event.target.value })}
                        value={item.name}
                      />
                    </label>
                    <label>
                      {t("common.category")}
                      <select
                        onChange={(event) => updateDraft(item.id, { categoryId: event.target.value })}
                        value={item.categoryId}
                      >
                        {categories.map((category) => (
                          <option key={category.id} value={category.id}>
                            {translateCategoryLabel(category.name, category.slug)}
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
                        {item.showOriginal ? t("batch.cleaned") : t("batch.original")}
                      </button>
                      <button className={styles.secondary} onClick={() => setCroppingId(item.id)} type="button">
                        Adjust crop
                      </button>
                      <button
                        className={styles.secondary}
                        onClick={() => updateDraft(item.id, { removed: true })}
                        type="button"
                      >
                        {t("common.remove")}
                      </button>
                    </div>
                  </article>
                ),
              )}
            </div>
            <button className={styles.primary} disabled={busy || visible.length === 0} onClick={() => void saveAll()} type="button">
              {t("batch.saveAll", { count: visible.length })}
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

function matchBatchCategory(item: BatchItem, categories: Category[]): Category | undefined {
  const hint = (item.category_hint || "").toLowerCase().trim();
  // A skirt is never a dress, even when the model's bucket hint says dress.
  if (/skirt|חצאית/i.test(`${item.label} ${hint}`)) {
    const skirts = categories.find((category) => category.slug === "skirts");
    if (skirts) {
      return skirts;
    }
  }
  if (!hint) {
    return undefined;
  }
  return (
    categories.find((category) => category.slug === hint || category.name.toLowerCase() === hint) ??
    categories.find((category) => category.name.toLowerCase().includes(hint))
  );
}

function toDraft(item: BatchItem, categories: Category[]): DraftItem {
  const match = matchBatchCategory(item, categories);
  return {
    id: item.id,
    name: item.label,
    categoryId: match?.id ?? pendingClassificationCategoryId(categories),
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
