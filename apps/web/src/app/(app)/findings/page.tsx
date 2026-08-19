"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { findingsApi } from "@/lib/endpoints/domain";
import { PageShell } from "@/components/page-shell";
import { Card, CardContent, Select, Badge } from "@/components/ui/base";
import { Button } from "@/components/ui/button";
import { AlertTriangle, ShieldAlert } from "lucide-react";
import type { FindingStatus } from "@/types";

const NEXT_STATUS: Record<FindingStatus, FindingStatus | null> = {
  open: "acknowledged",
  acknowledged: "closed",
  closed: null,
};

const NEXT_LABEL: Record<FindingStatus, string> = {
  open: "Acknowledge",
  acknowledged: "Close",
  closed: "Selesai",
};

export default function FindingsPage() {
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const qc = useQueryClient();

  const { data: findings, isLoading } = useQuery({
    queryKey: ["findings", severity, status],
    queryFn: () =>
      findingsApi
        .list({ ...(severity ? { severity } : {}), ...(status ? { status_: status } : {}) })
        .then((r) => r.data),
  });

  const updateStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: FindingStatus }) => findingsApi.updateStatus(id, status),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["findings"] }),
  });

  return (
    <PageShell title="Findings">
      <div className="mb-4 flex flex-wrap gap-3">
        <Select value={severity} onChange={(e) => setSeverity(e.target.value)} className="w-48">
          <option value="">Semua severity</option>
          <option value="critical">Critical</option>
          <option value="super_critical">Super Critical</option>
        </Select>
        <Select value={status} onChange={(e) => setStatus(e.target.value)} className="w-48">
          <option value="">Semua status</option>
          <option value="open">Open</option>
          <option value="acknowledged">Acknowledged</option>
          <option value="closed">Closed</option>
        </Select>
      </div>

      {isLoading ? (
        <div className="text-sm text-gray-500">Memuat findings…</div>
      ) : !findings || findings.length === 0 ? (
        <div className="rounded-xl border border-dashed border-gray-300 p-10 text-center text-sm text-gray-500">
          Tidak ada finding untuk filter ini.
        </div>
      ) : (
        <div className="space-y-3">
          {findings.map((f) => {
            const next = NEXT_STATUS[f.status];
            return (
              <Card key={f.id}>
                <CardContent className="flex items-center justify-between gap-4">
                  <div className="flex items-start gap-3">
                    {f.severity === "super_critical" ? (
                      <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-red-600" />
                    ) : (
                      <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
                    )}
                    <div>
                      <div className="font-medium text-gray-900">{f.description || "Temuan tanpa deskripsi"}</div>
                      <div className="mt-1 text-xs text-gray-500">{new Date(f.created_at).toLocaleString("id-ID")}</div>
                      <div className="mt-2 flex gap-2">
                        <Badge variant={f.severity}>{f.severity}</Badge>
                        <Badge variant={f.status}>{f.status}</Badge>
                      </div>
                    </div>
                  </div>
                  {next && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => updateStatus.mutate({ id: f.id, status: next })}
                      disabled={updateStatus.isPending}
                    >
                      {NEXT_LABEL[f.status]}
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
