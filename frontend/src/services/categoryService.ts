import { http } from "./http";
import type { ApiListResponse } from "../types/api";
import type { Category } from "../types/category";

export async function getCategories(): Promise<ApiListResponse<Category>> {
  const response = await http.get<ApiListResponse<Category>>("/categories");
  return response.data;
}
