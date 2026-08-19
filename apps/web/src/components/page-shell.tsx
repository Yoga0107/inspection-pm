"use client";

import { Loader2 } from "lucide-react";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { Topbar } from "@/components/topbar";

export function PageShell({ title, children }: { title: string; children: React.ReactNode }) {
  const { data: user } = useCurrentUser();

  if (!user) {
    return (
      <div className="flex flex-1 items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-brand-600" />
      </div>
    );
  }

  return (
    <>
      <Topbar user={user} title={title} />
      <main className="flex-1 overflow-y-auto p-6">{children}</main>
    </>
  );
}
