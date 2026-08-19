import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { Me } from "@/types";

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  user: Me | null;
  setSession: (accessToken: string, refreshToken: string) => void;
  setUser: (user: Me) => void;
  clear: () => void;
}

// PRD §7 menyarankan token di httpOnly cookie (lebih tahan XSS). Backend rilis ini
// mengembalikan token lewat JSON body (bukan cookie), jadi disimpan di localStorage
// via zustand persist supaya sesi bertahan lintas reload. TODO keamanan lanjutan:
// pindahkan ke httpOnly cookie + Next.js Route Handler sebagai proxy sesi kalau
// threat model butuh proteksi XSS lebih ketat.
export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      accessToken: null,
      refreshToken: null,
      user: null,
      setSession: (accessToken, refreshToken) => set({ accessToken, refreshToken }),
      setUser: (user) => set({ user }),
      clear: () => set({ accessToken: null, refreshToken: null, user: null }),
    }),
    { name: "pm-auth" }
  )
);
