import { http } from "./http";
import type {
  ImageTokenResponse,
  LoginRequest,
  RegisterRequest,
  TokenResponse,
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

export async function getMe(): Promise<User> {
  const response = await http.get<User>("/auth/me");
  return response.data;
}
