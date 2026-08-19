"use client";

import { useQuery } from "@tanstack/react-query";
import { tasksApi } from "@/lib/endpoints/tasks";
import { BAND_LABEL, BAND_CLASS } from "@/lib/threshold";
import { Loader2 } from "lucide-react";
import type { ThresholdBand } from "@/types";

function formatValue(a: { input_type: string; value_text: string | null; value_number: number | null; value_bool: boolean | null; unit: string | null }) {
  if (a.input_type === "boolean") return a.value_bool === null ? "-" : a.value_bool ? "Ya" : "Tidak";
  if (a.input_type === "numeric") return a.value_number === null ? "-" : `${a.value_number}${a.unit ? ` ${a.unit}` : ""}`;
  return a.value_text || "-";
}

export function TaskResultsView({ taskId }: { taskId: string }) {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["task-results", taskId],
    queryFn: () => tasksApi.results(taskId).then((r) => r.data),
  });

  if (isLoading) {
    return (
      <div className="flex items-center gap-2 py-4 text-sm text-gray-500">
        <Loader2 className="h-4 w-4 animate-spin" /> Memuat detail pekerjaan…
      </div>
    );
  }

  if (isError || !data) {
    return <div className="py-4 text-sm text-red-500">Gagal memuat detail hasil inspeksi.</div>;
  }

  return (
    <div className="space-y-4">
      <div>
        <div className="mb-2 text-xs font-semibold uppercase text-gray-400">Jawaban Checklist</div>
        <div className="space-y-2">
          {data.answers.length === 0 ? (
            <div className="text-sm text-gray-400">Tidak ada jawaban tercatat.</div>
          ) : (
            data.answers.map((a) => (
              <div key={a.item_id} className="flex items-start justify-between gap-3 rounded-lg border border-gray-100 p-2.5">
                <div>
                  <div className="text-sm text-gray-900">{a.label}</div>
                  <div className="text-sm font-medium text-gray-700">{formatValue(a)}</div>
                  {a.note && <div className="mt-0.5 text-xs text-gray-400">Catatan: {a.note}</div>}
                </div>
                {a.band && (
                  <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ${BAND_CLASS[a.band as ThresholdBand]}`}>
                    {BAND_LABEL[a.band as ThresholdBand]}
                  </span>
                )}
              </div>
            ))
          )}
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <div>
          <div className="mb-1 text-xs font-semibold uppercase text-gray-400">Kondisi Umum</div>
          <div className="text-sm text-gray-700">{data.general_condition || "-"}</div>
        </div>
        <div>
          <div className="mb-1 text-xs font-semibold uppercase text-gray-400">Temuan</div>
          <div className="text-sm text-gray-700">{data.findings_note || "-"}</div>
        </div>
        <div>
          <div className="mb-1 text-xs font-semibold uppercase text-gray-400">Tindakan Sementara</div>
          <div className="text-sm text-gray-700">{data.temporary_action || "-"}</div>
        </div>
      </div>

      {data.photos.length > 0 && (
        <div>
          <div className="mb-1 text-xs font-semibold uppercase text-gray-400">Foto</div>
          <div className="text-xs text-gray-500">{data.photos.length} foto terlampir.</div>
        </div>
      )}
    </div>
  );
}