import { http } from "./http";
import type {
  ChangePasswordPayload,
  ImageTokenResponse,
  InviteCreatedResponse,
  LoginRequest,
  RegisterRequest,
  StylePreferencesPayload,
  TokenResponse,
  UpdateProfilePayload,
  User,
} from "../types/auth";

export async function login(payload: LoginRequest): Promise<TokenResponse> {
  const response = await http.post<TokenResponse>("/auth/login", payload);
  return response.data;
}

export async function getImageToken(): Promise<ImageTokenResponse> {
  const response = await http.get<ImageTokenResponse>("/auth/image-token");
  return response.data;
}

export async function register(payload: RegisterRequest): Promise<User> {
  const response = await http.post<User>("/auth/register", payload);
  return response.data;
}

export async function createInvite(): Promise<InviteCreatedResponse> {
  const response = await http.post<InviteCreatedResponse>("/auth/invites");
  return response.data;
}

export async function registerWithInvite(
  token: string,
  payload: RegisterRequest,
): Promise<User> {
  const response = await http.post<User>(
    `/auth/invites/${encodeURIComponent(token)}/register`,
    payload,
  );
  return response.data;
}

export async function acceptTerms(): Promise<User> {
  const response = await http.post<User>("/auth/me/consent");
  return response.data;
}

export async function getMe(): Promise<User> {
  const response = await http.get<User>("/auth/me");
  return response.data;
}

export async function updateProfile(payload: UpdateProfilePayload): Promise<User> {
  const response = await http.put<User>("/auth/me", payload);
  return response.data;
}

export async function updateStylePreferences(
  payload: StylePreferencesPayload,
): Promise<User> {
  const response = await http.put<User>("/auth/me/style-preferences", payload);
  return response.data;
}

export async function changePassword(payload: ChangePasswordPayload): Promise<void> {
  await http.put("/auth/me/password", payload);
}

export async function deleteAccount(): Promise<void> {
  await http.delete("/auth/me");
}
