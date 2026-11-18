export interface ApiListResponse<T> {
  items: T[];
  total: number;
}

export interface ApiErrorPayload {
  error?: {
    code?: string;
    message?: string;
    details?: Record<string, unknown>;
  };
}
