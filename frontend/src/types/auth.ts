export interface AuthUser {
  id: string;
  email: string;
  display_name: string;
  plan: string;
  is_active: boolean;
  preferences: Record<string, unknown>;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: AuthUser;
}

export interface RegisterPayload {
  email: string;
  display_name: string;
  password: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface ProfileUpdatePayload {
  display_name?: string;
  preferences?: Record<string, unknown>;
}
