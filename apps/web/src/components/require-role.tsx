"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import type { UserRole } from "@/types";

// Guard sisi client untuk UX (redirect halus) -- otorisasi sesungguhnya TETAP ditegakkan
// di backend (require_roles), guard ini bukan satu-satunya lapis keamanan.
export function RequireRole({ roles, children }: { roles: UserRole[]; children: React.ReactNode }) {
  const router = useRouter();
  const { data: user, isLoading } = useCurrentUser();

  useEffect(() => {
    if (!isLoading && user && !roles.includes(user.role)) {
      router.replace("/dashboard");
    }
  }, [user, isLoading, roles, router]);

  if (isLoading || !user || !roles.includes(user.role)) {
    return null;
  }

  return <>{children}</>;
}