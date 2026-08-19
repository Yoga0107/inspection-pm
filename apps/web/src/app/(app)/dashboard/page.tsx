"use client";

import { useQuery } from "@tanstack/react-query";
import { reportsApi } from "@/lib/endpoints/core";
import { PageShell } from "@/components/page-shell";
import { Card, CardContent } from "@/components/ui/base";
import { ClipboardList, CheckCircle2, AlertTriangle, Clock, ShieldAlert, ShieldCheck } from "lucide-react";

function StatCard({
  label,
  value,
  icon: Icon,
  tone = "default",
}: {
  label: string;
  value: number;
  icon: React.ComponentType<{ className?: string }>;
  tone?: "default" | "warn" | "danger" | "success";
}) {
  const toneClasses = {
    default: "bg-brand-50 text-brand-700",
    warn: "bg-amber-50 text-amber-700",
    danger: "bg-red-50 text-red-700",
    success: "bg-green-50 text-green-700",
  }[tone];

  return (
    <Card>
      <CardContent className="flex items-center gap-4">
        <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-lg ${toneClasses}`}>
          <Icon className="h-5 w-5" />
        </div>
        <div>
          <div className="text-2xl font-bold text-gray-900">{value}</div>
          <div className="text-sm text-gray-500">{label}</div>
        </div>
      </CardContent>
    </Card>
  );
}

export default function DashboardPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["daily-summary"],
    queryFn: () => reportsApi.dailySummary().then((r) => r.data),
  });

  return (
    <PageShell title="Dashboard">
      {isLoading || !data ? (
        <div className="text-sm text-gray-500">Memuat ringkasan…</div>
      ) : (
        <div className="space-y-6">
          <div>
            <h2 className="mb-3 text-sm font-semibold text-gray-500">Ringkasan Hari Ini — {data.date}</h2>
            <div className="grid grid-cols-2 gap-4 md:grid-cols-3">
              <StatCard label="Total Task" value={data.total_tasks} icon={ClipboardList} />
              <StatCard label="Selesai" value={data.completed_tasks} icon={CheckCircle2} tone="success" />
              <StatCard label="Overdue" value={data.overdue_tasks} icon={Clock} tone="danger" />
            </div>
          </div>
          <div>
            <h2 className="mb-3 text-sm font-semibold text-gray-500">Findings</h2>
            <div className="grid grid-cols-2 gap-4 md:grid-cols-3">
              <StatCard label="Critical" value={data.findings_critical} icon={AlertTriangle} tone="warn" />
              <StatCard label="Super Critical" value={data.findings_super_critical} icon={ShieldAlert} tone="danger" />
            </div>
          </div>
          <div>
            <h2 className="mb-3 text-sm font-semibold text-gray-500">Menunggu Approval</h2>
            <div className="grid grid-cols-2 gap-4 md:grid-cols-3">
              <StatCard label="Menunggu Supervisor" value={data.pending_supervisor_approval} icon={ShieldCheck} />
              <StatCard label="Menunggu Planner/Manager" value={data.pending_planner_approval} icon={ShieldCheck} />
            </div>
          </div>
        </div>
      )}
    </PageShell>
  );
}
