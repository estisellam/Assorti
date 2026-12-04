export interface User {
  id: string;
  email: string;
  display_name: string;
  avatar_url: string | null;
  style_preferences: Record<string, unknown> | null;
  terms_accepted_at: string | null;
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

export interface InviteCreatedResponse {
  invite_url: string;
  expires_at: string;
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

export interface UpdateProfilePayload {
  email: string;
  first_name: string;
  last_name: string;
  phone: string;
  birth_date: string;
  gender: string;
  address: string;
  city: string;
  postal_code: string;
  bio: string;
}

export interface ChangePasswordPayload {
  current_password: string;
  new_password: string;
}

export interface StylePreferencesPayload {
  brands: string[];
  colors: string[];
  occasions: string[];
  seasons: string[];
  styles: string[];
}
