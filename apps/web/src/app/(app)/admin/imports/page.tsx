"use client";

import { useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { importsApi } from "@/lib/endpoints/domain";
import { PageShell } from "@/components/page-shell";
import { Card, CardContent, Select, Badge } from "@/components/ui/base";
import { Button } from "@/components/ui/button";
import { Download, Upload, Loader2, CheckCircle2, XCircle } from "lucide-react";

const ENTITIES = [
  { value: "asset_nodes", label: "Equipment Tree (asset_nodes)" },
  { value: "checklist_items", label: "Master Checklist Item" },
  { value: "checklist_item_thresholds", label: "Parameter Validasi (Threshold)" },
  { value: "inspection_schedules", label: "Jadwal Inspeksi" },
];

export default function AdminImportsPage() {
  const [entity, setEntity] = useState("asset_nodes");
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [validateResult, setValidateResult] = useState<Awaited<ReturnType<typeof importsApi.validate>>["data"] | null>(
    null
  );

  const { data: history, refetch: refetchHistory } = useQuery({
    queryKey: ["import-history"],
    queryFn: () => importsApi.history().then((r) => r.data),
  });

  const downloadTemplate = useMutation({
    mutationFn: () => importsApi.downloadTemplate(entity),
  });

  const validate = useMutation({
    mutationFn: (file: File) => importsApi.validate(entity, file).then((r) => r.data),
    onSuccess: (data) => setValidateResult(data),
  });

  const commit = useMutation({
    mutationFn: (batchId: string) => importsApi.commit(entity, batchId).then((r) => r.data),
    onSuccess: () => {
      setValidateResult(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      refetchHistory();
    },
  });

  return (
    <PageShell title="Import Data Master">
      <Card className="mb-6">
        <CardContent className="space-y-4">
          <div className="flex flex-wrap items-end gap-3">
            <div className="w-72">
              <label className="mb-1 block text-xs text-gray-500">Jenis data</label>
              <Select
                value={entity}
                onChange={(e) => {
                  setEntity(e.target.value);
                  setValidateResult(null);
                }}
              >
                {ENTITIES.map((e) => (
                  <option key={e.value} value={e.value}>
                    {e.label}
                  </option>
                ))}
              </Select>
            </div>
            <Button type="button" variant="outline" onClick={() => downloadTemplate.mutate()} disabled={downloadTemplate.isPending}>
              {downloadTemplate.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
              Unduh Template
            </Button>
          </div>

          <div>
            <label className="mb-1 block text-xs text-gray-500">Upload file CSV</label>
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) validate.mutate(file);
              }}
              className="block text-sm text-gray-600 file:mr-3 file:rounded-lg file:border-0 file:bg-brand-50 file:px-3 file:py-2 file:text-sm file:font-medium file:text-brand-700 hover:file:bg-brand-100"
            />
          </div>

          {validate.isPending && (
            <div className="flex items-center gap-2 text-sm text-gray-500">
              <Loader2 className="h-4 w-4 animate-spin" /> Memvalidasi file…
            </div>
          )}

          {validateResult && (
            <div className="space-y-3 rounded-lg border border-gray-200 p-4">
              <div className="flex flex-wrap gap-4 text-sm">
                <span>Total baris: <b>{validateResult.total_rows}</b></span>
                <span className="text-green-600">Valid: <b>{validateResult.valid_rows}</b></span>
                <span className="text-red-600">Error: <b>{validateResult.error_rows.length}</b></span>
              </div>

              {validateResult.error_rows.length > 0 && (
                <div className="max-h-48 overflow-y-auto rounded-lg bg-red-50 p-3 text-xs text-red-700">
                  {validateResult.error_rows.map((e, idx) => (
                    <div key={idx}>
                      Baris {e.row}: {e.error}
                    </div>
                  ))}
                </div>
              )}

              {validateResult.preview.length > 0 && (
                <div className="overflow-x-auto rounded-lg border border-gray-100">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-gray-50">
                      <tr>
                        {Object.keys(validateResult.preview[0]).map((col) => (
                          <th key={col} className="px-3 py-2 font-medium text-gray-500">
                            {col}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {validateResult.preview.slice(0, 10).map((row, idx) => (
                        <tr key={idx} className="border-t border-gray-100">
                          {Object.values(row).map((val, i) => (
                            <td key={i} className="px-3 py-2 text-gray-700">
                              {val}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <Button
                onClick={() => commit.mutate(validateResult.batch_id)}
                disabled={validateResult.valid_rows === 0 || commit.isPending}
              >
                {commit.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                Konfirmasi & Commit {validateResult.valid_rows} baris
              </Button>
              {commit.isSuccess && (
                <div className="text-sm text-green-600">
                  Berhasil: {commit.data.created} dibuat, {commit.data.updated} diperbarui.
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      <div className="mb-3 text-sm font-semibold text-gray-500">Riwayat Import</div>
      <div className="space-y-2">
        {history?.map((b) => (
          <Card key={b.id}>
            <CardContent className="flex items-center justify-between">
              <div>
                <div className="text-sm font-medium text-gray-900">{b.file_name}</div>
                <div className="text-xs text-gray-500">
                  {b.entity} · {b.success_rows}/{b.total_rows} berhasil
                  {b.uploaded_at && ` · ${new Date(b.uploaded_at).toLocaleString("id-ID")}`}
                </div>
              </div>
              <Badge variant={b.status === "committed" ? "normal" : b.status === "failed" ? "super_critical" : "default"}>
                <span className="flex items-center gap-1">
                  {b.status === "committed" ? (
                    <CheckCircle2 className="h-3 w-3" />
                  ) : b.status === "failed" ? (
                    <XCircle className="h-3 w-3" />
                  ) : (
                    <Upload className="h-3 w-3" />
                  )}
                  {b.status}
                </span>
              </Badge>
            </CardContent>
          </Card>
        ))}
      </div>
    </PageShell>
  );
}