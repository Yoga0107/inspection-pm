"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  ClipboardCheck,
  ShieldCheck,
  AlertTriangle,
  Network,
  ListChecks,
  CalendarClock,
  Upload,
  History,
  Building2,
  Users,
  LogOut,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import type { UserRole } from "@/types";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  roles: UserRole[];
}

// Manajemen user & plant sengaja dipisah dari role planner_manager dan dibatasi hanya
// untuk superadmin -- planner_manager mengelola data operasional (checklist, jadwal,
// import, audit log), bukan akun/akses pengguna maupun daftar plant itu sendiri.
const NAV_ITEMS: NavItem[] = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard, roles: ["technician", "supervisor", "planner_manager", "superadmin"] },
  { href: "/inspection", label: "Inspeksi", icon: ClipboardCheck, roles: ["technician"] },
  { href: "/approvals", label: "Approval", icon: ShieldCheck, roles: ["supervisor", "planner_manager"] },
  { href: "/findings", label: "Findings", icon: AlertTriangle, roles: ["technician", "supervisor", "planner_manager"] },
  { href: "/assets", label: "Equipment Tree", icon: Network, roles: ["technician", "supervisor", "planner_manager"] },
  { href: "/admin/checklist", label: "Master Checklist", icon: ListChecks, roles: ["planner_manager"] },
  { href: "/admin/schedules", label: "Jadwal Inspeksi", icon: CalendarClock, roles: ["planner_manager"] },
  { href: "/admin/imports", label: "Import Data", icon: Upload, roles: ["planner_manager"] },
  { href: "/admin/audit-logs", label: "Audit Log", icon: History, roles: ["planner_manager", "superadmin"] },
  { href: "/admin/plants", label: "Manajemen Plant", icon: Building2, roles: ["superadmin"] },
  { href: "/admin/users", label: "Manajemen User", icon: Users, roles: ["superadmin"] },
];

export function Sidebar({ role }: { role: UserRole }) {
  const pathname = usePathname();
  const clear = useAuthStore((s) => s.clear);
  const items = NAV_ITEMS.filter((item) => item.roles.includes(role));

  return (
    <aside className="flex h-full w-64 shrink-0 flex-col border-r border-gray-200 bg-white">
      <div className="border-b border-gray-100 p-4">
        <div className="text-lg font-bold text-brand-700">Plant Maintenance</div>
        <div className="text-xs text-gray-500">Modul Inspeksi</div>
      </div>
      <nav className="flex-1 space-y-1 overflow-y-auto p-3">
        {items.map((item) => {
          const active = pathname === item.href || pathname.startsWith(item.href + "/");
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                active ? "bg-brand-50 text-brand-700" : "text-gray-600 hover:bg-gray-50"
              )}
            >
              <Icon className="h-5 w-5" />
              {item.label}
            </Link>
          );
        })}
      </nav>
      <div className="border-t border-gray-100 p-3">
        <button
          onClick={() => {
            clear();
            window.location.href = "/login";
          }}
          className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium text-gray-600 hover:bg-gray-50"
        >
          <LogOut className="h-5 w-5" />
          Keluar
        </button>
      </div>
    </aside>
  );
}