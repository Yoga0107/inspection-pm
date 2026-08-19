"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { schedulesApi, checklistTemplatesApi } from "@/lib/endpoints/domain";
import { assetsApi } from "@/lib/endpoints/assets";
import { PageShell } from "@/components/page-shell";
import { Card, CardContent, Input, Select, Badge } from "@/components/ui/base";
import { Button } from "@/components/ui/button";
import { Plus, Trash2, Loader2 } from "lucide-react";

export default function AdminSchedulesPage() {
  const qc = useQueryClient();
  const [form, setForm] = useState({
    asset_node_id: "",
    template_id: "",
    frequency: "daily",
    shift: "",
    assigned_role: "technician",
  });

  const { data: schedules, isLoading } = useQuery({
    queryKey: ["schedules"],
    queryFn: () => schedulesApi.list().then((r) => r.data),
  });

  const { data: assets } = useQuery({
    queryKey: ["assets", "tree", "all"],
    queryFn: () => assetsApi.tree().then((r) => r.data),
  });

  const { data: templates } = useQuery({
    queryKey: ["checklist-templates"],
    queryFn: () => checklistTemplatesApi.list().then((r) => r.data),
  });

  const assetMap = new Map(assets?.map((a) => [a.id, a]) ?? []);
  const templateMap = new Map(templates?.map((t) => [t.id, t]) ?? []);

  const create = useMutation({
    mutationFn: () =>
      schedulesApi.create({
        asset_node_id: form.asset_node_id,
        template_id: form.template_id,
        frequency: form.frequency,
        shift: form.shift || undefined,
        assigned_role: form.assigned_role || undefined,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["schedules"] });
      setForm((f) => ({ ...f, asset_node_id: "", template_id: "" }));
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => schedulesApi.remove(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["schedules"] }),
  });

  return (
    <PageShell title="Jadwal Inspeksi">
      <Card className="mb-6">
        <CardContent>
          <div className="mb-3 text-sm font-medium text-gray-900">Buat Jadwal Baru</div>
          <div className="flex flex-wrap items-end gap-3">
            <div className="min-w-[200px] flex-1">
              <label className="mb-1 block text-xs text-gray-500">Equipment</label>
              <Select value={form.asset_node_id} onChange={(e) => setForm((f) => ({ ...f, asset_node_id: e.target.value }))}>
                <option value="">Pilih aset…</option>
                {assets?.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.path.replaceAll(".", " / ")}
                  </option>
                ))}
              </Select>
            </div>
            <div className="min-w-[200px] flex-1">
              <label className="mb-1 block text-xs text-gray-500">Checklist Template</label>
              <Select value={form.template_id} onChange={(e) => setForm((f) => ({ ...f, template_id: e.target.value }))}>
                <option value="">Pilih template…</option>
                {templates?.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </Select>
            </div>
            <div className="w-32">
              <label className="mb-1 block text-xs text-gray-500">Frekuensi</label>
              <Select value={form.frequency} onChange={(e) => setForm((f) => ({ ...f, frequency: e.target.value }))}>
                <option value="daily">Daily</option>
                <option value="weekly">Weekly (Senin)</option>
                <option value="monthly">Monthly (tgl 1)</option>
              </Select>
            </div>
            <div className="w-28">
              <label className="mb-1 block text-xs text-gray-500">Shift</label>
              <Input value={form.shift} onChange={(e) => setForm((f) => ({ ...f, shift: e.target.value }))} placeholder="Pagi" />
            </div>
            <div className="w-36">
              <label className="mb-1 block text-xs text-gray-500">Role Ditugaskan</label>
              <Select value={form.assigned_role} onChange={(e) => setForm((f) => ({ ...f, assigned_role: e.target.value }))}>
                <option value="technician">Semua technician</option>
              </Select>
            </div>
            <Button
              onClick={() => create.mutate()}
              disabled={!form.asset_node_id || !form.template_id || create.isPending}
            >
              {create.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
              Buat
            </Button>
          </div>
          <p className="mt-2 text-xs text-gray-400">
            Task harian dibuat otomatis oleh job Celery mengikuti jadwal ini (lihat backend
            app/services/scheduling.py) — bukan seketika saat jadwal dibuat.
          </p>
        </CardContent>
      </Card>

      {isLoading ? (
        <div className="text-sm text-gray-500">Memuat jadwal…</div>
      ) : !schedules || schedules.length === 0 ? (
        <div className="rounded-xl border border-dashed border-gray-300 p-10 text-center text-sm text-gray-500">
          Belum ada jadwal inspeksi.
        </div>
      ) : (
        <div className="space-y-2">
          {schedules.map((s) => (
            <Card key={s.id}>
              <CardContent className="flex items-center justify-between">
                <div>
                  <div className="text-sm font-medium text-gray-900">
                    {assetMap.get(s.asset_node_id)?.name ?? s.asset_node_id}
                  </div>
                  <div className="text-xs text-gray-500">
                    {templateMap.get(s.template_id)?.name ?? s.template_id} · {s.frequency}
                    {s.shift && ` · Shift ${s.shift}`}
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <Badge variant={s.is_active ? "normal" : "default"}>{s.is_active ? "Aktif" : "Nonaktif"}</Badge>
                  <button onClick={() => remove.mutate(s.id)} className="text-gray-400 hover:text-red-600">
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </PageShell>
  );
}
