import { create } from "zustand";

interface AuthState {
  accessToken: string | null;
  setAccessToken: (token: string | null) => void;
  logout: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  accessToken: localStorage.getItem("gitsense_access_token"),
  setAccessToken: (token) => {
    if (token) localStorage.setItem("gitsense_access_token", token);
    else localStorage.removeItem("gitsense_access_token");
    set({ accessToken: token });
  },
  logout: () => {
    localStorage.removeItem("gitsense_access_token");
    set({ accessToken: null });
  },
}));
