import { useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";

import { CreateOutfitModal } from "../components/outfits/CreateOutfitModal";
import { DeleteOutfitDialog } from "../components/outfits/DeleteOutfitDialog";
import { OutfitsEmptyState } from "../components/outfits/OutfitsEmptyState";
import { OutfitsFilters } from "../components/outfits/OutfitsFilters";
import { OutfitsGrid } from "../components/outfits/OutfitsGrid";
import { OutfitsSkeleton } from "../components/outfits/OutfitsSkeleton";
import { OutfitsToolbar } from "../components/outfits/OutfitsToolbar";
import {
  useOutfitsData,
  type OutfitsFiltersState,
} from "../hooks/useOutfitsData";
import { routes } from "../routes/paths";
import { getApiErrorMessage } from "../services/http";
import type { ClothingItem } from "../types/clothingItem";
import type { Outfit, OutfitPayload } from "../types/outfit";
import styles from "./OutfitsPage.module.css";

const defaultFilters: OutfitsFiltersState = {
  favoritesOnly: false,
  occasion: "",
  season: "",
  sort: "newest",
};

export function OutfitsPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { id } = useParams<{ id?: string }>();
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [filters, setFilters] = useState<OutfitsFiltersState>(defaultFilters);
  const [searchTerm, setSearchTerm] = useState("");
  const [outfitToDelete, setOutfitToDelete] = useState<Outfit | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [mutationError, setMutationError] = useState<string | null>(null);

  const {
    categories,
    clothingItems,
    createOutfit,
    deleteOutfit,
    duplicateOutfit,
    error,
    isLoading,
    outfits,
    total,
    updateOutfit,
  } = useOutfitsData(filters);

  const activeRouteOutfit = useMemo(
    () => (id ? outfits.find((outfit) => outfit.id === id) ?? null : null),
    [id, outfits],
  );

  const isNewRoute = location.pathname === `${routes.outfits}/new`;
  const isEditRoute = Boolean(id && location.pathname.endsWith("/edit"));
  const shouldShowForm = isNewRoute || isEditRoute || Boolean(id);

  const visibleOutfits = useMemo(() => {
    const normalizedSearch = searchTerm.trim().toLowerCase();

    if (!normalizedSearch) {
      return outfits;
    }

    return outfits.filter((outfit) =>
      [outfit.name, outfit.description, outfit.occasion, outfit.season]
        .filter(Boolean)
        .join(" ")
        .toLowerCase()
        .includes(normalizedSearch),
    );
  }, [outfits, searchTerm]);

  const hasActiveFilters =
    Boolean(searchTerm.trim()) ||
    Boolean(filters.season) ||
    Boolean(filters.occasion) ||
    filters.favoritesOnly;

  useEffect(() => {
    if (!id || isLoading || activeRouteOutfit) {
      return;
    }

    navigate(routes.outfits, { replace: true });
  }, [activeRouteOutfit, id, isLoading, navigate]);

  function closeForm(): void {
    setMutationError(null);
    navigate(routes.outfits);
  }

  async function handleSubmit(
    payload: OutfitPayload,
    _selectedItems: ClothingItem[],
  ): Promise<void> {
    setIsSaving(true);
    setMutationError(null);

    try {
      if (activeRouteOutfit) {
        await updateOutfit(activeRouteOutfit.id, payload);
      } else {
        await createOutfit(payload);
      }

      closeForm();
    } catch (submitError) {
      setMutationError(getApiErrorMessage(submitError));
    } finally {
      setIsSaving(false);
    }
  }

  async function handleDelete(): Promise<void> {
    if (!outfitToDelete) {
      return;
    }

    setIsDeleting(true);
    setMutationError(null);

    try {
      await deleteOutfit(outfitToDelete.id);
      setOutfitToDelete(null);
    } catch (deleteError) {
      setMutationError(getApiErrorMessage(deleteError));
    } finally {
      setIsDeleting(false);
    }
  }

  async function handleDuplicate(outfit: Outfit): Promise<void> {
    setMutationError(null);

    try {
      await duplicateOutfit(outfit);
    } catch (duplicateError) {
      setMutationError(getApiErrorMessage(duplicateError));
    }
  }

  return (
    <div className={styles.page}>
      <OutfitsToolbar
        count={total}
        filtersOpen={filtersOpen}
        onCreate={() => navigate(`${routes.outfits}/new`)}
        onSearchChange={setSearchTerm}
        onSortChange={(sort) => setFilters((current) => ({ ...current, sort }))}
        onToggleFilters={() => setFiltersOpen((current) => !current)}
        searchValue={searchTerm}
        sortValue={filters.sort}
      />

      <OutfitsFilters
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

      {isLoading ? <OutfitsSkeleton /> : null}

      {!isLoading && !error && visibleOutfits.length > 0 ? (
        <OutfitsGrid
          onDelete={setOutfitToDelete}
          onDuplicate={handleDuplicate}
          onEdit={(outfit) => navigate(`${routes.outfits}/${outfit.id}/edit`)}
          outfits={visibleOutfits}
        />
      ) : null}

      {!isLoading && !error && visibleOutfits.length === 0 ? (
        <OutfitsEmptyState
          hasFilters={hasActiveFilters}
          onCreate={() => navigate(`${routes.outfits}/new`)}
        />
      ) : null}

      <CreateOutfitModal
        categories={categories}
        clothingItems={clothingItems}
        initialOutfit={activeRouteOutfit}
        isOpen={shouldShowForm && (isNewRoute || Boolean(activeRouteOutfit))}
        isSaving={isSaving}
        onClose={closeForm}
        onSubmit={handleSubmit}
      />

      <DeleteOutfitDialog
        isDeleting={isDeleting}
        onClose={() => setOutfitToDelete(null)}
        onConfirm={handleDelete}
        outfit={outfitToDelete}
      />
    </div>
  );
}
