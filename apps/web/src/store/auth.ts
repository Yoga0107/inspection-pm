import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { Me } from "@/types";

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  user: Me | null;
  // true setelah zustand selesai membaca localStorage saat pertama kali dimuat di
  // browser. WAJIB dicek sebelum memutuskan redirect ke /login berdasarkan
  // accessToken -- rehydrate berjalan ASINKRON setelah mount, jadi accessToken
  // masih bernilai null sesaat di render pertama meski sesi sebenarnya valid.
  // Tanpa flag ini, setiap reload halaman akan salah mendeteksi "belum login"
  // dan melempar user kembali ke /login walau sesinya masih aktif.
  hasHydrated: boolean;
  setSession: (accessToken: string, refreshToken: string) => void;
  setUser: (user: Me) => void;
  clear: () => void;
  setHasHydrated: (value: boolean) => void;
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
      hasHydrated: false,
      setSession: (accessToken, refreshToken) => set({ accessToken, refreshToken }),
      setUser: (user) => set({ user }),
      clear: () => set({ accessToken: null, refreshToken: null, user: null }),
      setHasHydrated: (value) => set({ hasHydrated: value }),
    }),
    {
      name: "pm-auth",
      // Jangan simpan hasHydrated ke localStorage -- ini murni flag runtime,
      // harus selalu mulai dari false di setiap load baru.
      partialize: (state) => ({
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
        user: state.user,
      }),
      // PENTING: TIDAK memakai `onRehydrateStorage` di sini. zustand-persist bisa
      // menjalankan proses rehydrate secara SINKRON, tepat di tengah pemanggilan
      // create(...) di bawah -- pada saat itu `const useAuthStore` di bawah BELUM
      // selesai di-assign (masih temporal dead zone). Kalau callback rehydrate
      // mereferensikan `useAuthStore` (baik langsung maupun lewat closure),
      // JavaScript akan melempar "Cannot access 'useAuthStore' before
      // initialization". Sebagai gantinya, listener hidrasi didaftarkan di
      // BAWAH, setelah `useAuthStore` selesai dibuat -- lihat kode setelah blok
      // create() ini.
    }
  )
);

// Didaftarkan SETELAH useAuthStore selesai dibuat (bukan di dalam config persist
// di atas) supaya aman dari TDZ error yang dijelaskan pada komentar di atas.
useAuthStore.persist.onFinishHydration(() => {
  useAuthStore.getState().setHasHydrated(true);
});

// Fallback: pada beberapa kasus (localStorage kosong / rehydrate super cepat),
// proses hidrasi bisa saja sudah selesai duluan sebelum listener di atas sempat
// terdaftar. Cek langsung sebagai jaring pengaman supaya hasHydrated tidak
// tersangkut di `false` selamanya.
if (useAuthStore.persist.hasHydrated()) {
  useAuthStore.getState().setHasHydrated(true);
}
