export interface User {
  id: string;
  email: string;
  display_name: string;
  avatar_url: string | null;
  style_preferences: Record<string, unknown> | null;
  created_at: string;
  updated_at: string | null;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  display_name: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

export interface ImageTokenResponse {
  token: string;
  expires_in: number;
}
