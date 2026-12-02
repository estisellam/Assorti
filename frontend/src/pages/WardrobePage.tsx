import { useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { AddClothingModal } from "../components/wardrobe/AddClothingModal";
import { BatchUploadDialog } from "../components/wardrobe/BatchUploadDialog";
import { CategoryTabs } from "../components/wardrobe/CategoryTabs";
import { GarmentAnalysisDialog } from "../components/wardrobe/GarmentAnalysisDialog";
import { DeleteClothingModal } from "../components/wardrobe/DeleteClothingModal";
import { WardrobeEmptyState } from "../components/wardrobe/WardrobeEmptyState";
import { WardrobeFilters } from "../components/wardrobe/WardrobeFilters";
import { WardrobeGrid } from "../components/wardrobe/WardrobeGrid";
import { WardrobeSkeleton } from "../components/wardrobe/WardrobeSkeleton";
import { WardrobeToolbar } from "../components/wardrobe/WardrobeToolbar";
import {
  useWardrobeData,
  type WardrobeFiltersState,
} from "../hooks/useWardrobeData";
import { routes } from "../routes/paths";
import { analysisStillRunning, trackGarmentAnalysis } from "../services/backgroundAnalysis";
import { getApiErrorMessage } from "../services/http";
import { ClothingService } from "../services/clothingItemService";
import { categorySlugFor } from "../components/wardrobe/garmentTaxonomy";
import type { ClothingItem, ClothingItemPayload } from "../types/clothingItem";
import styles from "./WardrobePage.module.css";

function rememberAnalysis(item: ClothingItem): void {
  if (analysisStillRunning(item.analysis_status)) {
    trackGarmentAnalysis(item.id);
  }
}

const defaultFilters: WardrobeFiltersState = {
  categoryId: "",
  favoritesOnly: false,
  occasion: "",
  season: "",
  sort: "newest",
};

export function WardrobePage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { id } = useParams<{ id?: string }>();
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [filters, setFilters] = useState<WardrobeFiltersState>(defaultFilters);
  const [searchTerm, setSearchTerm] = useState("");
  const [itemToDelete, setItemToDelete] = useState<ClothingItem | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [searchParams, setSearchParams] = useSearchParams();
  const [batchOpen, setBatchOpen] = useState(false);
  const [fallbackFile, setFallbackFile] = useState<File | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [analysisItem, setAnalysisItem] = useState<ClothingItem | null>(null);
  const [analysisBusy, setAnalysisBusy] = useState(false);
  const [allItems, setAllItems] = useState<ClothingItem[]>([]);

  const {
    categories,
    confirmFashionMetadata,
    createItem,
    deleteItem,
    error,
    isLoading,
    items,
    reanalyzeItem,
    removeItemImage,
    updateItemImageCrop,
    total,
    updateItem,
    uploadItemImage,
  } = useWardrobeData(filters);

  useEffect(() => {
    if (!analysisItem) return;
    const fresh = items.find((item) => item.id === analysisItem.id);
    if (fresh) setAnalysisItem(fresh);
  }, [analysisItem, items]);

  useEffect(() => {
    for (const item of items) {
      rememberAnalysis(item);
    }
  }, [items]);

  // Category tabs need every category's count regardless of the active
  // category filter, so they're fetched unfiltered here rather than reusing
  // `items` (which is server-filtered by the current `filters.categoryId`).
  useEffect(() => {
    void ClothingService.list({}).then((response) => setAllItems(response.items)).catch(() => undefined);
  }, [items]);

  const categoryCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const item of allItems) {
      counts.set(item.category_id, (counts.get(item.category_id) ?? 0) + 1);
    }
    return counts;
  }, [allItems]);

  const reviewCount = useMemo(
    () =>
      allItems.filter(
        (item) =>
          item.review_needed ||
          item.analysis_status === "pending_review" ||
          item.analysis_status === "scene_review" ||
          item.analysis_status === "failed",
      ).length,
    [allItems],
  );

  const activeRouteItem = useMemo(
    () => (id ? items.find((item) => item.id === id) ?? null : null),
    [id, items],
  );

  const isNewRoute = location.pathname === `${routes.wardrobe}/new`;
  const isEditRoute = Boolean(id && location.pathname.endsWith("/edit"));
  const shouldShowForm = isNewRoute || isEditRoute || Boolean(id);

  const visibleItems = useMemo(() => {
    const normalizedSearch = searchTerm.trim().toLowerCase();

    if (!normalizedSearch) {
      return items;
    }

    return items.filter((item) => {
      const searchable = [
        item.name,
        item.brand,
        item.category_name,
        item.color,
        item.season,
        item.occasion,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();

      return searchable.includes(normalizedSearch);
    });
  }, [items, searchTerm]);

  const hasActiveFilters =
    Boolean(searchTerm.trim()) ||
    Boolean(filters.categoryId) ||
    Boolean(filters.season) ||
    Boolean(filters.occasion) ||
    filters.favoritesOnly;

  useEffect(() => {
    if (!id || isLoading || activeRouteItem) {
      return;
    }

    navigate(routes.wardrobe, { replace: true });
  }, [activeRouteItem, id, isLoading, navigate]);

  useEffect(() => {
    if (searchParams.get("batch") !== "1") {
      return;
    }
    setBatchOpen(true);
    const next = new URLSearchParams(searchParams);
    next.delete("batch");
    setSearchParams(next, { replace: true });
  }, [searchParams, setSearchParams]);

  function closeForm(): void {
    setMutationError(null);
    setFallbackFile(null);
    navigate(routes.wardrobe);
  }

  async function handleSubmit(
    payload: ClothingItemPayload,
    imageFile: File | null,
  ): Promise<void> {
    setIsSaving(true);
    setMutationError(null);

    try {
      let savedItem: ClothingItem;

      if (!activeRouteItem && imageFile) {
        const placeholder = await createItem({ ...payload, name: "New item" });
        setAnalysisItem({ ...placeholder, analysis_status: "uploading" });
        try {
          savedItem = await uploadItemImage(placeholder.id, imageFile);
          rememberAnalysis(savedItem);
        } catch (uploadError) {
          await deleteItem(placeholder.id).catch(() => undefined);
          setAnalysisItem(null);
          throw uploadError;
        }
        setAnalysisItem(savedItem);
        closeForm();
        return;
      }

      if (activeRouteItem) {
        savedItem = await updateItem(activeRouteItem.id, payload);
      } else {
        savedItem = await createItem(payload);
      }

      closeForm();
    } catch (submitError) {
      setMutationError(getApiErrorMessage(submitError));
    } finally {
      setIsSaving(false);
    }
  }

  async function handleConfirmAnalysis(item: ClothingItem, metadata: NonNullable<ClothingItem["fashion_metadata"]>): Promise<void> {
    setAnalysisBusy(true);
    setMutationError(null);
    try {
      const predictedCategorySlug = categorySlugFor(metadata.engine_bucket, metadata.subcategory);
      await updateItem(item.id, {
        name: metadata.display_name || item.name || "New item",
        category_id: categories.find((category) => category.slug === predictedCategorySlug)?.id ?? item.category_id,
        color: metadata.primary_color ?? item.color,
      });
      await confirmFashionMetadata(item.id, metadata);
      setAnalysisItem(null);
    } catch (error) {
      setMutationError(getApiErrorMessage(error));
      throw error;
    } finally {
      setAnalysisBusy(false);
    }
  }

  async function handleReanalyze(item: ClothingItem): Promise<void> {
    setAnalysisBusy(true);
    try {
      const updated = await reanalyzeItem(item.id);
      rememberAnalysis(updated);
      setAnalysisItem(updated);
    } catch (error) {
      setMutationError(getApiErrorMessage(error));
      throw error;
    } finally {
      setAnalysisBusy(false);
    }
  }

  async function handleDelete(): Promise<void> {
    if (!itemToDelete) {
      return;
    }

    setIsDeleting(true);
    setMutationError(null);

    try {
      await deleteItem(itemToDelete.id);
      setItemToDelete(null);
    } catch (deleteError) {
      setMutationError(getApiErrorMessage(deleteError));
    } finally {
      setIsDeleting(false);
    }
  }

  async function handleReplacePhoto(item: ClothingItem, file: File): Promise<void> {
    const updated = await uploadItemImage(item.id, file);
    rememberAnalysis(updated);
    setAnalysisItem(updated);
  }

  async function handleRemovePhoto(item: ClothingItem): Promise<void> {
    setAnalysisItem(await removeItemImage(item.id));
  }

  async function handleUpdatePhotoCrop(
    item: ClothingItem,
    crop: ClothingItem["image_crop"],
  ): Promise<void> {
    setAnalysisItem(await updateItemImageCrop(item.id, crop ?? null));
  }

  async function handleToggleFavorite(item: ClothingItem): Promise<void> {
    try {
      await updateItem(item.id, { is_favorite: !item.is_favorite });
    } catch (toggleError) {
      setMutationError(getApiErrorMessage(toggleError));
    }
  }

  return (
    <div className={styles.page}>
      <WardrobeToolbar
        itemCount={total}
        onAdd={() => navigate(`${routes.wardrobe}/new`)}
        onAddSeveral={() => setBatchOpen(true)}
        onSearchChange={setSearchTerm}
        onToggleFilters={() => setFiltersOpen((current) => !current)}
        reviewCount={reviewCount}
        searchValue={searchTerm}
      />

      <WardrobeFilters
        filters={filters}
        isOpen={filtersOpen}
        onChange={setFilters}
        onClear={() => {
          setFilters(defaultFilters);
          setSearchTerm("");
        }}
      />

      <CategoryTabs
        categories={categories}
        counts={categoryCounts}
        onSelect={(categoryId) => setFilters((current) => ({ ...current, categoryId }))}
        selectedCategoryId={filters.categoryId}
        totalCount={allItems.length}
      />

      {error ? (
        <div className={styles.error} role="alert">
          {error}
        </div>
      ) : null}

      {mutationError ? (
        <div className={styles.error} role="alert">
          {mutationError}
        </div>
      ) : null}

      {isLoading ? <WardrobeSkeleton /> : null}

      {!isLoading && !error && visibleItems.length > 0 ? (
        <WardrobeGrid
          items={visibleItems}
          onDelete={setItemToDelete}
          onEdit={(item) => navigate(`${routes.wardrobe}/${item.id}/edit`)}
          onReview={setAnalysisItem}
          onToggleFavorite={(item) => void handleToggleFavorite(item)}
        />
      ) : null}

      {!isLoading && !error && visibleItems.length === 0 ? (
        <WardrobeEmptyState
          hasFilters={hasActiveFilters}
          onAdd={() => navigate(`${routes.wardrobe}/new`)}
        />
      ) : null}

      <BatchUploadDialog
        categories={categories}
        isOpen={batchOpen}
        onClose={() => setBatchOpen(false)}
        onFallback={(file, message) => {
          setFallbackFile(file);
          setMutationError(message);
          setBatchOpen(false);
          navigate(`${routes.wardrobe}/new`);
        }}
        onSaved={() => {
          setBatchOpen(false);
          window.location.reload();
        }}
      />

      <AddClothingModal
        categories={categories}
        initialImageFile={fallbackFile}
        initialItem={activeRouteItem}
        isOpen={shouldShowForm && (isNewRoute || Boolean(activeRouteItem))}
        isSaving={isSaving}
        submitError={mutationError}
        onClose={closeForm}
        onSubmit={handleSubmit}
        onReanalyze={(item) => handleReanalyze(item).catch(() => undefined)}
      />

      {analysisItem ? (
        <GarmentAnalysisDialog
          item={analysisItem}
          items={items}
          busy={analysisBusy}
          error={mutationError}
          onClose={() => setAnalysisItem(null)}
          onConfirm={handleConfirmAnalysis}
          onReanalyze={handleReanalyze}
          onManualEdit={(item) => {
            setAnalysisItem(null);
            navigate(`${routes.wardrobe}/${item.id}/edit`);
          }}
          onDelete={async (item) => {
            await deleteItem(item.id);
            setAnalysisItem(null);
          }}
          onRemovePhoto={handleRemovePhoto}
          onReplacePhoto={handleReplacePhoto}
          onUpdatePhotoCrop={handleUpdatePhotoCrop}
        />
      ) : null}

      <DeleteClothingModal
        isDeleting={isDeleting}
        item={itemToDelete}
        onClose={() => setItemToDelete(null)}
        onConfirm={handleDelete}
      />
    </div>
  );
}
