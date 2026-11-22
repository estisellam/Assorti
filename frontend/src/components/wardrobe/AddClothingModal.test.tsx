import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AddClothingModal } from "./AddClothingModal";
import type { Category } from "../../types/category";

const categories: Category[] = [{ id: "cat-1", name: "Tops", slug: "tops", icon: null, sort_order: 1, is_system: true, created_at: "2026-01-01" }];
afterEach(cleanup);

describe("photo-first clothing modal", () => {
  it("analyzes a selected photo without requiring name or category fields", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    const { container } = render(<AddClothingModal categories={categories} isOpen isSaving={false} onClose={vi.fn()} onSubmit={onSubmit} />);
    fireEvent.change(container.querySelector('input[type="file"]') as HTMLInputElement, { target: { files: [new File(["photo"], "shirt.jpg", { type: "image/jpeg" })] } });
    fireEvent.click(screen.getByRole("button", { name: "Analyze photo" }));
    await waitFor(() => expect(onSubmit).toHaveBeenCalled());
    expect(onSubmit.mock.calls[0][0]).toMatchObject({ name: "New item", category_id: "cat-1" });
    expect(onSubmit.mock.calls[0][1]).toBeInstanceOf(File);
  });

  it("validates only after choosing Add without photo and allows manual fallback", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<AddClothingModal categories={categories} isOpen isSaving={false} onClose={vi.fn()} onSubmit={onSubmit} />);
    fireEvent.click(screen.getByRole("button", { name: "Add without photo" }));
    fireEvent.click(screen.getByRole("button", { name: "Add item" }));
    expect(await screen.findByText("Name is required.")).toBeTruthy();
    expect(screen.getByText("Category is required.")).toBeTruthy();
    expect(onSubmit).not.toHaveBeenCalled();
  });
});
