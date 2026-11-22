export interface ApiListResponse<T> {
  items: T[];
  total: number;
}

export interface ApiErrorPayload {
  detail?: string;
  error?: {
    code?: string;
    message?: string;
    details?: Record<string, unknown>;
  };
}
