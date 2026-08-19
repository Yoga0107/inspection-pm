"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { auditLogsApi } from "@/lib/endpoints/domain";
import { PageShell } from "@/components/page-shell";
import { Card, CardContent, Input, Badge } from "@/components/ui/base";
import { History } from "lucide-react";

const ACTION_VARIANT: Record<string, "normal" | "critical" | "super_critical" | "default"> = {
  create: "normal",
  update: "default",
  delete: "super_critical",
  restore: "normal",
  approve: "normal",
  reject: "critical",
  import: "default",
};

export default function AuditLogsPage() {
  const [entity, setEntity] = useState("");

  const { data: logs, isLoading } = useQuery({
    queryKey: ["audit-logs", entity],
    queryFn: () => auditLogsApi.list(entity ? { entity } : {}).then((r) => r.data),
  });

  return (
    <PageShell title="Audit Log">
      <div className="mb-4 max-w-xs">
        <Input placeholder="Filter entity (mis. asset_nodes)" value={entity} onChange={(e) => setEntity(e.target.value)} />
      </div>

      {isLoading ? (
        <div className="text-sm text-gray-500">Memuat audit log…</div>
      ) : !logs || logs.length === 0 ? (
        <div className="rounded-xl border border-dashed border-gray-300 p-10 text-center text-sm text-gray-500">
          Tidak ada entri audit log.
        </div>
      ) : (
        <div className="space-y-2">
          {logs.map((log) => (
            <Card key={log.id}>
              <CardContent className="flex items-start gap-3">
                <History className="mt-0.5 h-4 w-4 shrink-0 text-gray-400" />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={ACTION_VARIANT[log.action] ?? "default"}>{log.action}</Badge>
                    <span className="text-sm font-medium text-gray-900">{log.entity}</span>
                    <span className="text-xs text-gray-400">{log.entity_id.slice(0, 8)}…</span>
                  </div>
                  <div className="mt-1 text-xs text-gray-500">
                    Actor {log.actor_id.slice(0, 8)}… · {new Date(log.created_at).toLocaleString("id-ID")}
                  </div>
                  {log.diff && (
                    <pre className="mt-2 overflow-x-auto rounded-lg bg-gray-50 p-2 text-[11px] text-gray-600">
                      {JSON.stringify(log.diff, null, 2)}
                    </pre>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </PageShell>
  );
}
