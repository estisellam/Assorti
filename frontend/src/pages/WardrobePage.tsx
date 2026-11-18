import { useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";

import { AddClothingModal } from "../components/wardrobe/AddClothingModal";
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

  const {
    categories,
    createItem,
    deleteItem,
    error,
    isLoading,
    items,
    total,
    updateItem,
    uploadItemImage,
  } = useWardrobeData(filters);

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

      if (activeRouteItem) {
        savedItem = await updateItem(activeRouteItem.id, payload);
      } else {
        savedItem = await createItem(payload);
      }

      if (imageFile) {
        await uploadItemImage(savedItem.id, imageFile);
      }

      closeForm();
    } catch (submitError) {
      setMutationError(getApiErrorMessage(submitError));
    } finally {
      setIsSaving(false);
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
        onClose={closeForm}
        onSubmit={handleSubmit}
      />

      <DeleteClothingModal
        isDeleting={isDeleting}
        item={itemToDelete}
        onClose={() => setItemToDelete(null)}
        onConfirm={handleDelete}
      />
    </div>
  );
}
