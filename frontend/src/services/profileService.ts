import { getCategories } from "./categoryService";
import { getClothingItems } from "./clothingItemService";
import { http } from "./http";
import { getOutfits } from "./outfitService";
import { getMe } from "./authService";
import type { Category } from "../types/category";
import type { ClothingItem } from "../types/clothingItem";
import type { Outfit } from "../types/outfit";
import type { User } from "../types/auth";

export interface ProfileSnapshot {
  categories: Category[];
  clothingItems: ClothingItem[];
  outfits: Outfit[];
  user: User;
}

export async function getProfileSnapshot(): Promise<ProfileSnapshot> {
  const [user, categoryList, clothingList, outfitList] = await Promise.all([
    getMe(),
    getCategories(),
    getClothingItems(),
    getOutfits(),
  ]);

  return {
    categories: categoryList.items,
    clothingItems: clothingList.items,
    outfits: outfitList.items,
    user,
  };
}

export async function uploadProfileAvatar(image: File): Promise<User> {
  const formData = new FormData();
  formData.append("image", image);

  const response = await http.post<User>("/auth/me/avatar", formData, {
    headers: {
      "Content-Type": "multipart/form-data",
    },
  });
  return response.data;
}

export async function deleteProfileAvatar(): Promise<User> {
  const response = await http.delete<User>("/auth/me/avatar");
  return response.data;
}
