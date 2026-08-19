"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { tasksApi } from "@/lib/endpoints/tasks";
import { assetsApi } from "@/lib/endpoints/assets";
import { PageShell } from "@/components/page-shell";
import { Card, CardContent, Select } from "@/components/ui/base";
import { Badge } from "@/components/ui/base";
import { ChevronRight, MapPin } from "lucide-react";
import type { TaskStatus } from "@/types";

const STATUS_LABEL: Record<TaskStatus, string> = {
  pending: "Pending",
  in_progress: "In Progress",
  submitted: "Submitted",
  supervisor_approved: "Disetujui Supervisor",
  planner_approved: "Closed",
  rejected: "Ditolak — Perlu Revisi",
  overdue: "Overdue",
};

export default function InspectionPage() {
  const [status, setStatus] = useState<string>("");

  const { data: tasks, isLoading } = useQuery({
    queryKey: ["tasks", "today", status],
    queryFn: () =>
      tasksApi.list({ date_: "today", ...(status ? { status_: status } : {}) }).then((r) => r.data),
  });

  const { data: assets } = useQuery({
    queryKey: ["assets", "tree", "all"],
    queryFn: () => assetsApi.tree().then((r) => r.data),
  });

  const assetMap = useMemo(() => {
    const map = new Map<string, { name: string; path: string }>();
    assets?.forEach((a) => map.set(a.id, { name: a.name, path: a.path }));
    return map;
  }, [assets]);

  const done = tasks?.filter((t) => t.status !== "pending" && t.status !== "in_progress").length ?? 0;
  const total = tasks?.length ?? 0;

  return (
    <PageShell title="Inspeksi Hari Ini">
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="text-sm text-gray-600">
          Progres hari ini: <span className="font-semibold text-gray-900">{done}/{total}</span> selesai
        </div>
        <Select value={status} onChange={(e) => setStatus(e.target.value)} className="sm:w-56">
          <option value="">Semua status</option>
          <option value="pending">Pending</option>
          <option value="in_progress">In Progress</option>
          <option value="submitted">Submitted</option>
          <option value="overdue">Overdue</option>
        </Select>
      </div>

      {isLoading ? (
        <div className="text-sm text-gray-500">Memuat task…</div>
      ) : !tasks || tasks.length === 0 ? (
        <div className="rounded-xl border border-dashed border-gray-300 p-10 text-center text-sm text-gray-500">
          Tidak ada task inspeksi untuk filter ini.
        </div>
      ) : (
        <div className="space-y-3">
          {tasks.map((task) => {
            const asset = assetMap.get(task.asset_node_id);
            return (
              <Link key={task.id} href={`/inspection/${task.id}`}>
                <Card className="transition-shadow hover:shadow-md">
                  <CardContent className="flex items-center justify-between gap-4">
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 text-xs text-gray-500">
                        <MapPin className="h-3.5 w-3.5" />
                        <span className="truncate">{asset ? asset.path.replaceAll(".", " / ") : task.asset_node_id}</span>
                      </div>
                      <div className="mt-1 truncate font-medium text-gray-900">{asset?.name ?? "Aset"}</div>
                      <div className="mt-1 flex items-center gap-2 text-xs text-gray-500">
                        {task.shift && <span>Shift {task.shift}</span>}
                        {task.priority && <span>· Prioritas {task.priority}</span>}
                        <span>· Jatuh tempo {task.due_date}</span>
                      </div>
                    </div>
                    <div className="flex shrink-0 items-center gap-3">
                      <Badge variant={task.status}>{STATUS_LABEL[task.status]}</Badge>
                      <ChevronRight className="h-4 w-4 text-gray-400" />
                    </div>
                  </CardContent>
                </Card>
              </Link>
            );
          })}
        </div>
      )}
    </PageShell>
  );
}
