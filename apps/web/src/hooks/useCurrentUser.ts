"use client";

import { useQuery } from "@tanstack/react-query";
import { authApi } from "@/lib/endpoints/core";
import { useAuthStore } from "@/store/auth";

export function useCurrentUser() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const setUser = useAuthStore((s) => s.setUser);

  return useQuery({
    queryKey: ["me"],
    enabled: !!accessToken,
    queryFn: async () => {
      const res = await authApi.me();
      setUser(res.data);
      return res.data;
    },
    staleTime: 5 * 60_000,
  });
}
