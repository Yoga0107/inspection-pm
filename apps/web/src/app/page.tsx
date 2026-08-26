"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import { useAuthStore } from "@/store/auth";

export default function RootPage() {
  const router = useRouter();
  const accessToken = useAuthStore((s) => s.accessToken);
  const hasHydrated = useAuthStore((s) => s.hasHydrated);

  // Guard SSR/CSR: server tidak tahu isi localStorage sama sekali, jadi output SSR
  // untuk halaman ini HARUS identik dengan render client pertama SEBELUM efek apa
  // pun berjalan -- kalau tidak, React akan melempar hydration mismatch. Dengan
  // `mounted` dimulai dari false di kedua sisi (server & first client render),
  // komponen ini selalu merender `null` pada render pertama, baru menampilkan
  // spinner setelah `useEffect` berjalan (yang hanya terjadi di client, sesudah
  // hydration selesai). Ini pola standar Next.js App Router untuk UI yang
  // bergantung pada state client-only seperti localStorage.
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!mounted || !hasHydrated) return;
    router.replace(accessToken ? "/dashboard" : "/login");
  }, [mounted, hasHydrated, accessToken, router]);

  if (!mounted) return null;

  return (
    <div className="flex h-screen items-center justify-center">
      <Loader2 className="h-6 w-6 animate-spin text-brand-600" />
    </div>
  );
}
