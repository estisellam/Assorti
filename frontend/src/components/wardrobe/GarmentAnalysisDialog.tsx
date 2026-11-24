import { useEffect, useRef, useState } from "react";
import { Image as ImageIcon } from "lucide-react";

import type { ClothingItem, GarmentFashionMetadata } from "../../types/clothingItem";
import type { ImageCropRect } from "../../utils/garmentCrop";
import { resolveMediaUrl } from "../../utils/imageUrl";
import { GarmentPhotoCropper } from "./GarmentPhotoCropper";
import {
  COLORS,
  FITS,
  MATERIALS,
  OCCASIONS,
  PATTERNS,
  REVIEW_BUCKETS,
  SEASONS,
  SILHOUETTES,
  STYLES,
  SUBTYPES,
  applyBucketFieldRules,
  reconcileForBucket,
  visibleEditFields,
} from "./garmentTaxonomy";
import styles from "./GarmentAnalysisDialog.module.css";

type Props = {
  item: ClothingItem;
  items: ClothingItem[];
  busy?: boolean;
  error?: string | null;
  onClose: () => void;
  onConfirm: (item: ClothingItem, metadata: GarmentFashionMetadata) => Promise<void>;
  onReanalyze: (item: ClothingItem) => Promise<void>;
  onDelete: (item: ClothingItem) => Promise<void>;
  onManualEdit?: (item: ClothingItem) => void;
  onReplacePhoto?: (item: ClothingItem, file: File) => Promise<void>;
  onRemovePhoto?: (item: ClothingItem) => Promise<void>;
  onUpdatePhotoCrop?: (item: ClothingItem, crop: ImageCropRect | null) => Promise<void>;
};

export function GarmentAnalysisDialog({ item, items, busy = false, error, onClose, onConfirm, onReanalyze, onDelete, onManualEdit, onReplacePhoto, onRemovePhoto, onUpdatePhotoCrop }: Props) {
  const [metadata, setMetadata] = useState<GarmentFashionMetadata>(item.fashion_metadata ?? {});
  const [phase, setPhase] = useState(item.analysis_status ?? "pending");
  const [localError, setLocalError] = useState<string | null>(null);
  const [cropOpen, setCropOpen] = useState(false);
  const [removeConfirmOpen, setRemoveConfirmOpen] = useState(false);
  const [photoBusy, setPhotoBusy] = useState(false);
  const replaceInputRef = useRef<HTMLInputElement | null>(null);
  const duplicateId = metadata.possible_duplicate_item_id;
  const duplicate = items.find((entry) => entry.id === duplicateId);
  const isScene = phase === "scene_review" || metadata.scene_type === "multiple_garments" || metadata.scene_type === "worn_outfit";
  const imageUrl = resolveMediaUrl(item.image_path);
  const bucket = metadata.engine_bucket ?? "";

  async function replacePhoto(file: File): Promise<void> {
    setPhotoBusy(true);
    setLocalError(null);
    try {
      await onReplacePhoto?.(item, file);
    } catch (cause) {
      setLocalError(cause instanceof Error ? cause.message : "Could not replace the photo.");
    } finally {
      setPhotoBusy(false);
    }
  }

  async function removePhoto(): Promise<void> {
    setPhotoBusy(true);
    setLocalError(null);
    try {
      await onRemovePhoto?.(item);
      setRemoveConfirmOpen(false);
    } catch (cause) {
      setLocalError(cause instanceof Error ? cause.message : "Could not remove the photo.");
    } finally {
      setPhotoBusy(false);
    }
  }

  async function saveCrop(crop: ImageCropRect): Promise<void> {
    setPhotoBusy(true);
    setLocalError(null);
    try {
      await onUpdatePhotoCrop?.(item, crop);
      setCropOpen(false);
    } catch (cause) {
      setLocalError(cause instanceof Error ? cause.message : "Could not save the crop.");
    } finally {
      setPhotoBusy(false);
    }
  }

  useEffect(() => {
    setMetadata(item.fashion_metadata ?? {});
    setPhase(item.analysis_status ?? "pending");
    setLocalError(null);
  }, [item.id, item.analysis_status, item.fashion_metadata]);

  function update<K extends keyof GarmentFashionMetadata>(key: K, value: GarmentFashionMetadata[K]) {
    setMetadata((current) => applyBucketFieldRules({ ...current, [key]: value }));
  }

  function toggleList(key: "secondary_colors" | "suitable_seasons" | "occasions", value: string) {
    const current = metadata[key] ?? [];
    update(key, (current.includes(value) ? current.filter((entry) => entry !== value) : [...current, value]) as never);
  }

  function setStyle(value: string | null) {
    update("style_profiles", value ? [{ value: value.replaceAll("_", " "), confidence: 0.6 }] : []);
  }

  async function confirm() {
    setLocalError(null);
    try {
      await onConfirm(item, metadata);
      setPhase("confirmed");
    } catch (cause) {
      setLocalError(cause instanceof Error ? cause.message : "Could not save garment details. Try again.");
    }
  }

  async function reanalyze() {
    setLocalError(null);
    setPhase("queued");
    try {
      await onReanalyze(item);
    } catch (cause) {
      setPhase("failed");
      setLocalError(cause instanceof Error ? cause.message : "Could not retry analysis.");
    }
  }

  async function deleteNewItem() {
    setLocalError(null);
    try {
      await onDelete(item);
    } catch (cause) {
      setLocalError(cause instanceof Error ? cause.message : "Could not delete the new item.");
    }
  }

  function confidenceHint(field: string) {
    const value = metadata.field_confidence?.[field];
    return typeof value === "number" && value < 0.65 ? <small className={styles.hint}>Low confidence · {Math.round(value * 100)}%</small> : null;
  }

  return (
    <div className={styles.backdrop}>
      <section aria-labelledby="analysis-title" aria-modal="true" className={styles.dialog} role="dialog">
        <header className={styles.header}>
          <div><span className={styles.kicker}>Garment analysis</span><h2 id="analysis-title">{phase === "review" || phase === "pending_review" ? "Review suggested details" : "Analyzing your garment"}</h2></div>
          <button className={styles.close} onClick={onClose} type="button">Close</button>
        </header>
        <div className={styles.photoCol}>
          {imageUrl ? (
            <img alt={item.name} className={styles.image} src={imageUrl} />
          ) : (
            <div className={styles.placeholder}>
              <ImageIcon aria-hidden="true" size={28} />
              <span>Add a photo</span>
            </div>
          )}
          <div className={styles.photoActions}>
            {imageUrl ? (
              <button className={styles.secondary} disabled={photoBusy} onClick={() => setCropOpen(true)} type="button">Adjust photo</button>
            ) : null}
            <button className={styles.secondary} disabled={photoBusy} onClick={() => replaceInputRef.current?.click()} type="button">
              {imageUrl ? "Replace photo" : "Add photo"}
            </button>
            {imageUrl ? (
              <button className={`${styles.secondary} ${styles.danger}`} disabled={photoBusy} onClick={() => setRemoveConfirmOpen(true)} type="button">
                Remove photo
              </button>
            ) : null}
            <input
              accept="image/*"
              hidden
              onChange={(event) => {
                const file = event.target.files?.[0];
                event.target.value = "";
                if (file) void replacePhoto(file);
              }}
              ref={replaceInputRef}
              type="file"
            />
          </div>
        </div>
        {phase === "uploading" || phase === "queued" || phase === "analyzing" ? (
          <div className={styles.body} role="status"><p>{phase === "uploading" ? "Uploading your photo…" : phase === "queued" ? "Your photo is queued for analysis." : "Analyzing the garment…"}</p><span className={styles.progress} /></div>
        ) : null}
        {phase === "failed" || item.analysis_failed ? (
          <div className={styles.body}><p className={styles.error}>{localError ?? error ?? "We could not analyze this image. Check the image and vision provider, then try again."}</p><div className={styles.actions}><button className={styles.secondary} disabled={busy} onClick={() => void reanalyze()} type="button">Retry analysis</button><button className={styles.secondary} onClick={() => onManualEdit?.(item)} type="button">Fill in details manually</button><button className={styles.primary} onClick={onClose} type="button">Close</button></div></div>
        ) : null}
        {phase === "pending" ? <div className={styles.body}><p role="status">Analysis has not produced a review yet. Check that a Vision provider is enabled, then retry.</p><div className={styles.actions}><button className={styles.secondary} disabled={busy} onClick={() => void reanalyze()} type="button">Retry analysis</button><button className={styles.primary} onClick={onClose} type="button">Close</button></div></div> : null}
        {phase === "confirmed" ? <div className={styles.body}><p role="status">Garment details saved to your wardrobe.</p><button className={styles.primary} onClick={onClose} type="button">Done</button></div> : null}
        {isScene ? (
          <div className={styles.body}><p role="status">This photo appears to show multiple garments or a person wearing an outfit. Please choose a single-garment photo to analyze.</p><div className={styles.actions}><button className={styles.primary} onClick={onClose} type="button">Choose another photo</button></div></div>
        ) : null}
        {phase === "pending_review" && !isScene ? (
          <div className={styles.body}>
            <p>Check the suggested details and edit anything that is incorrect.</p>
            {duplicate ? <div className={styles.duplicate}><strong>Possible duplicate</strong>{duplicate.image_path ? <img alt="" src={resolveMediaUrl(duplicate.image_path) ?? undefined} /> : null}<span>{duplicate.name} · {duplicate.category_name}</span><button className={styles.secondary} disabled={busy} onClick={() => void deleteNewItem()} type="button">Delete new item</button></div> : null}
            {metadata.field_confidence && Object.entries(metadata.field_confidence).some(([, confidence]) => confidence < 0.65) ? <p className={styles.hint}>Dashed or low-confidence suggestions may need a closer look.</p> : null}
            <div className={styles.grid}>
              <label className={styles.field}>Garment category<select aria-label="Garment category" onChange={(event) => setMetadata((current) => reconcileForBucket(current, event.target.value))} value={bucket}><option value="">Choose category</option>{REVIEW_BUCKETS.map((value) => <option key={value} value={value}>{label(value)}</option>)}</select>{confidenceHint("engine_bucket")}</label>
              <label className={styles.field}>Subtype<select aria-label="Subtype" onChange={(event) => update("subcategory", event.target.value || null)} value={metadata.subcategory ?? ""}><option value="">Choose subtype</option>{(SUBTYPES[bucket] ?? []).map((value) => <option key={value} value={value}>{label(value)}</option>)}</select>{confidenceHint("subcategory")}</label>
              <label className={styles.field}>Primary color<select aria-label="Primary color" onChange={(event) => update("primary_color", event.target.value || null)} value={metadata.primary_color ?? ""}><option value="">Choose color</option>{COLORS.map((value) => <option key={value} value={value}>{label(value)}</option>)}</select>{confidenceHint("primary_color")}</label>
              <label className={styles.field}>Pattern<select aria-label="Pattern" onChange={(event) => update("pattern", event.target.value || null)} value={metadata.pattern ?? ""}><option value="">Choose pattern</option>{PATTERNS.map((value) => <option key={value} value={value}>{label(value)}</option>)}</select>{confidenceHint("pattern")}</label>
              <label className={styles.field}>Material<select aria-label="Material" onChange={(event) => update("material", event.target.value || null)} value={metadata.material ?? ""}><option value="">Choose material</option>{MATERIALS.map((value) => <option key={value} value={value}>{label(value)}</option>)}</select>{confidenceHint("material")}</label>
              <label className={styles.field}>Fit<select aria-label="Fit" onChange={(event) => update("fit", event.target.value || null)} value={metadata.fit ?? ""}><option value="">Choose fit</option>{FITS.map((value) => <option key={value} value={value}>{label(value)}</option>)}</select>{confidenceHint("fit")}</label>
              {bucket && visibleEditFields(bucket).has("silhouette") ? (
                <label className={styles.field}>Silhouette<select aria-label="Silhouette" onChange={(event) => update("silhouette", event.target.value || null)} value={metadata.silhouette ?? ""}><option value="">Choose silhouette</option>{SILHOUETTES.map((value) => <option key={value} value={value}>{label(value)}</option>)}</select>{confidenceHint("silhouette")}</label>
              ) : null}
              <label className={styles.field}>Style<select aria-label="Style" onChange={(event) => setStyle(event.target.value || null)} value={metadata.style_profiles?.[0]?.value.replaceAll(" ", "_") ?? ""}><option value="">Choose style</option>{STYLES.map((value) => <option key={value} value={value}>{label(value)}</option>)}</select></label>
              <label className={styles.field}>Formality<select aria-label="Formality" onChange={(event) => update("formality_score", event.target.value ? Number(event.target.value) : null)} value={metadata.formality_score ?? ""}><option value="">Choose formality</option>{FORMALITY_LEVELS.map((value) => <option key={value} value={value}>{value} · {formalityLabel(value)}</option>)}</select></label>
            </div>
            <fieldset className={styles.chips}><legend>Secondary colors</legend><div className={styles.chipRow}>{COLORS.map((value) => <button aria-pressed={(metadata.secondary_colors ?? []).includes(value)} className={styles.chip} key={value} onClick={() => toggleList("secondary_colors", value)} type="button">{label(value)}</button>)}</div></fieldset>
            <fieldset className={styles.choices}><legend>Suitable seasons</legend>{SEASONS.map((value) => <label key={value}><input checked={(metadata.suitable_seasons ?? []).includes(value)} onChange={() => toggleList("suitable_seasons", value)} type="checkbox" />{label(value)}</label>)}</fieldset>
            <fieldset className={styles.choices}><legend>Occasions</legend>{OCCASIONS.map((value) => <label key={value}><input checked={(metadata.occasions ?? []).includes(value)} onChange={() => toggleList("occasions", value)} type="checkbox" />{label(value)}</label>)}</fieldset>
            {localError || error ? <p className={styles.error} role="alert">{localError ?? error}</p> : null}
            <div className={styles.actions}><button className={styles.secondary} disabled={busy} onClick={() => void reanalyze()} type="button">Reanalyze</button>{duplicate ? <button className={styles.secondary} disabled={busy} onClick={() => setMetadata((current) => ({ ...current, possible_duplicate_item_id: null }))} type="button">Keep anyway</button> : null}<button className={styles.primary} disabled={busy} onClick={() => void confirm()} type="button">{busy ? "Saving…" : "Confirm and save"}</button></div>
          </div>
        ) : null}
      </section>
      {cropOpen && imageUrl ? (
        <GarmentPhotoCropper
          imageUrl={imageUrl}
          initialCrop={item.image_crop ?? null}
          onCancel={() => setCropOpen(false)}
          onSave={(crop) => void saveCrop(crop)}
        />
      ) : null}
      {removeConfirmOpen ? (
        <div className={styles.cropOverlay} role="presentation">
          <section aria-labelledby="remove-photo-title" aria-modal="true" className={styles.confirmDialog} role="dialog">
            <h3 id="remove-photo-title">Remove this photo?</h3>
            <p>The item stays in your wardrobe and shows an &quot;Add a photo&quot; placeholder until you add a new one.</p>
            <div className={styles.cropActions}>
              <button className={styles.secondary} disabled={photoBusy} onClick={() => setRemoveConfirmOpen(false)} type="button">Cancel</button>
              <button className={`${styles.primary} ${styles.danger}`} disabled={photoBusy} onClick={() => void removePhoto()} type="button">
                {photoBusy ? "Removing…" : "Remove photo"}
              </button>
            </div>
          </section>
        </div>
      ) : null}
    </div>
  );
}

function label(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

const FORMALITY_LEVELS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];

function formalityLabel(value: number): string {
  if (value <= 2) return "loungewear";
  if (value <= 4) return "casual";
  if (value <= 6) return "smart casual";
  if (value <= 8) return "formal";
  return "black tie";
}
