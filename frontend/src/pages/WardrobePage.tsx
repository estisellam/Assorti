import { useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";

import { AddClothingModal } from "../components/wardrobe/AddClothingModal";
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
import { getApiErrorMessage } from "../services/http";
import { BUCKET_TO_CATEGORY_SLUG } from "../components/wardrobe/garmentTaxonomy";
import type { ClothingItem, ClothingItemPayload } from "../types/clothingItem";
import styles from "./WardrobePage.module.css";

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
  const [isDeleting, setIsDeleting] = useState(false);
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [analysisItem, setAnalysisItem] = useState<ClothingItem | null>(null);
  const [analysisBusy, setAnalysisBusy] = useState(false);

  const {
    categories,
    confirmFashionMetadata,
    createItem,
    deleteItem,
    error,
    isLoading,
    items,
    reanalyzeItem,
    total,
    updateItem,
    uploadItemImage,
  } = useWardrobeData(filters);

  useEffect(() => {
    if (!analysisItem) return;
    const fresh = items.find((item) => item.id === analysisItem.id);
    if (fresh) setAnalysisItem(fresh);
  }, [analysisItem, items]);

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

  function closeForm(): void {
    setMutationError(null);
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
      const predictedCategorySlug = BUCKET_TO_CATEGORY_SLUG[metadata.engine_bucket ?? ""] ?? metadata.category;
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
      setAnalysisItem(await reanalyzeItem(item.id));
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

  return (
    <div className={styles.page}>
      <WardrobeToolbar
        itemCount={total}
        onAdd={() => navigate(`${routes.wardrobe}/new`)}
        onSearchChange={setSearchTerm}
        onSortChange={(sort) => setFilters((current) => ({ ...current, sort }))}
        onToggleFilters={() => setFiltersOpen((current) => !current)}
        searchValue={searchTerm}
        sortValue={filters.sort}
      />

      <WardrobeFilters
        categories={categories}
        filters={filters}
        isOpen={filtersOpen}
        onChange={setFilters}
        onClear={() => {
          setFilters(defaultFilters);
          setSearchTerm("");
        }}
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
        />
      ) : null}

      {!isLoading && !error && visibleItems.length === 0 ? (
        <WardrobeEmptyState
          hasFilters={hasActiveFilters}
          onAdd={() => navigate(`${routes.wardrobe}/new`)}
        />
      ) : null}

      <AddClothingModal
        categories={categories}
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
          categories={categories}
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
