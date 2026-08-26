"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import { useAuthStore } from "@/store/auth";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { Sidebar } from "@/components/sidebar";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const accessToken = useAuthStore((s) => s.accessToken);
  const hasHydrated = useAuthStore((s) => s.hasHydrated);
  // enabled di useCurrentUser sudah otomatis false kalau accessToken belum ada,
  // jadi query "me" tidak akan pernah dipanggil dengan token yang salah/kosong.
  const { data: user, isLoading, isError } = useCurrentUser();

  // Sama seperti app/page.tsx: server tidak tahu isi localStorage, jadi render
  // pertama di client (sebelum useEffect jalan) harus identik dengan SSR supaya
  // tidak terjadi hydration mismatch. `mounted` menjamin itu.
  const [mounted, setMounted] = useState(false);
  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    // PENTING: jangan evaluasi accessToken sebelum hasHydrated true. zustand-persist
    // membaca localStorage secara ASINKRON setelah mount, jadi accessToken masih
    // null sesaat di render pertama walau sesi sebenarnya masih valid -- tanpa
    // guard ini, setiap reload halaman akan salah redirect ke /login.
    if (!mounted || !hasHydrated) return;
    if (!accessToken) {
      router.replace("/login");
    }
  }, [mounted, hasHydrated, accessToken, router]);

  useEffect(() => {
    if (mounted && isError) {
      useAuthStore.getState().clear();
      router.replace("/login");
    }
  }, [mounted, isError, router]);

  if (!mounted || !hasHydrated || !accessToken || isLoading || !user) {
    return (
      <div className="flex h-screen items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-brand-600" />
      </div>
    );
  }

  return (
    <div className="flex h-screen overflow-hidden bg-gray-50">
      <Sidebar role={user.role} />
      <div className="flex flex-1 flex-col overflow-hidden">{children}</div>
    </div>
  );
}
