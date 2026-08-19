"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { reportsApi } from "@/lib/endpoints/core";
import { tasksApi } from "@/lib/endpoints/tasks";
import { assetsApi } from "@/lib/endpoints/assets";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { PageShell } from "@/components/page-shell";
import { TaskResultsView } from "@/components/task-results-view";
import { Card, CardContent, Textarea, Badge } from "@/components/ui/base";
import { Button } from "@/components/ui/button";
import { Check, X, Loader2, MapPin } from "lucide-react";

export default function ApprovalsPage() {
  const { data: user } = useCurrentUser();
  const role = user?.role === "planner_manager" ? "planner_manager" : "supervisor";
  const qc = useQueryClient();
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [expanded, setExpanded] = useState<string | null>(null);

  const { data: queue, isLoading } = useQuery({
    queryKey: ["approval-queue", role],
    enabled: !!user,
    queryFn: () => reportsApi.approvalQueue(role).then((r) => r.data),
  });

  const { data: assets } = useQuery({
    queryKey: ["assets", "tree", "all"],
    queryFn: () => assetsApi.tree().then((r) => r.data),
  });
  const assetMap = new Map(assets?.map((a) => [a.id, a]) ?? []);

  const decide = useMutation({
    mutationFn: ({ taskId, decision }: { taskId: string; decision: "approved" | "rejected" }) => {
      const note = notes[taskId];
      return role === "supervisor"
        ? tasksApi.approveSupervisor(taskId, decision, note)
        : tasksApi.approvePlanner(taskId, decision, note);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["approval-queue"] });
      qc.invalidateQueries({ queryKey: ["daily-summary"] });
      setExpanded(null);
    },
  });

  return (
    <PageShell title={role === "supervisor" ? "Approval — Supervisor" : "Approval — Planner/Manager (Final)"}>
      {isLoading ? (
        <div className="text-sm text-gray-500">Memuat antrean approval…</div>
      ) : !queue || queue.length === 0 ? (
        <div className="rounded-xl border border-dashed border-gray-300 p-10 text-center text-sm text-gray-500">
          Tidak ada laporan menunggu approval Anda saat ini.
        </div>
      ) : (
        <div className="space-y-3">
          {queue.map((item) => {
            const asset = assetMap.get(item.asset_node_id);
            return (
              <Card key={item.id}>
                <CardContent>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      {asset && (
                        <div className="flex items-center gap-1.5 text-xs text-gray-500">
                          <MapPin className="h-3.5 w-3.5" />
                          {asset.path.replaceAll(".", " / ")}
                        </div>
                      )}
                      <div className="text-sm font-medium text-gray-900">{asset?.name ?? `Task ${item.id.slice(0, 8)}…`}</div>
                      <div className="text-xs text-gray-500">Jatuh tempo {item.due_date}</div>
                    </div>
                    <Badge variant={item.status as never}>{item.status}</Badge>
                  </div>

                  {expanded === item.id ? (
                    <div className="mt-4 space-y-4 border-t border-gray-100 pt-4">
                      <TaskResultsView taskId={item.id} />

                      <Textarea
                        placeholder="Catatan (opsional untuk approve, isi alasan untuk reject)"
                        rows={2}
                        value={notes[item.id] ?? ""}
                        onChange={(e) => setNotes((prev) => ({ ...prev, [item.id]: e.target.value }))}
                      />
                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          onClick={() => decide.mutate({ taskId: item.id, decision: "approved" })}
                          disabled={decide.isPending}
                        >
                          {decide.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
                          Approve
                        </Button>
                        <Button
                          size="sm"
                          variant="danger"
                          onClick={() => decide.mutate({ taskId: item.id, decision: "rejected" })}
                          disabled={decide.isPending || !notes[item.id]?.trim()}
                          title={!notes[item.id]?.trim() ? "Isi catatan alasan penolakan dulu" : undefined}
                        >
                          <X className="h-4 w-4" />
                          Reject
                        </Button>
                        <Button size="sm" variant="ghost" onClick={() => setExpanded(null)}>
                          Tutup
                        </Button>
                      </div>
                    </div>
                  ) : (
                    <Button size="sm" variant="outline" className="mt-3" onClick={() => setExpanded(item.id)}>
                      Lihat Detail & Review
                    </Button>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </PageShell>
  );
}