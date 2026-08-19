"use client";

import { useEffect, useState } from "react";
import { Wifi, WifiOff } from "lucide-react";
import type { Me } from "@/types";

const ROLE_LABEL: Record<Me["role"], string> = {
  technician: "Teknisi",
  supervisor: "Supervisor",
  planner_manager: "Planner / Manager",
  superadmin: "Super Admin",
};

export function Topbar({ user, title }: { user: Me; title: string }) {
  // Indikator koneksi sederhana (PRD §4.7.7). Untuk deteksi yang lebih andal daripada
  // navigator.onLine saja, idealnya di-cross-check dengan GET /sync/ping berkala --
  // TODO: tambahkan health-check ping, saat ini baru pakai event browser online/offline.
  const [online, setOnline] = useState(true);

  useEffect(() => {
    setOnline(navigator.onLine);
    const handleOnline = () => setOnline(true);
    const handleOffline = () => setOnline(false);
    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, []);

  return (
    <header className="flex h-16 shrink-0 items-center justify-between border-b border-gray-200 bg-white px-6">
      <h1 className="text-lg font-semibold text-gray-900">{title}</h1>
      <div className="flex items-center gap-4">
        <span
          className={
            "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium " +
            (online ? "bg-green-100 text-green-700" : "bg-red-100 text-red-700")
          }
        >
          {online ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
          {online ? "Online" : "Offline"}
        </span>
        <div className="text-right">
          <div className="text-sm font-medium text-gray-900">{user.full_name}</div>
          <div className="text-xs text-gray-500">
            {ROLE_LABEL[user.role]}
            {user.plant_id === null && " · Corporate"}
          </div>
        </div>
      </div>
    </header>
  );
}