"use client";

import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { schedulesApi, checklistTemplatesApi } from "@/lib/endpoints/domain";
import { assetsApi } from "@/lib/endpoints/assets";
import { usersApi } from "@/lib/endpoints/users";
import { PageShell } from "@/components/page-shell";
import { Card, CardContent, Input, Select, Badge } from "@/components/ui/base";
import { Button } from "@/components/ui/button";
import { Plus, Trash2, Loader2 } from "lucide-react";
import { ASSET_LEVEL_LABEL, ASSET_LEVEL_ORDER, type AssetLevel, type AssetNode } from "@/types";

/**
 * Dropdown berjenjang mengikuti hierarki equipment tree:
 * System > Sub System > Equipment > Sub Equipment > Specification/Spare Part > Spare Part.
 * Setiap dropdown hanya menampilkan anak dari pilihan level sebelumnya, dan seluruh
 * dropdown di bawah level yang baru diubah otomatis di-reset (lihat handleSelect).
 */
function CascadingAssetPicker({
  assets,
  value,
  onChange,
}: {
  assets: AssetNode[] | undefined;
  value: string;
  onChange: (assetNodeId: string) => void;
}) {
  // selections[level] = id node yang dipilih pada level tsb
  const [selections, setSelections] = useState<Record<string, string>>({});

  // Kalau form direset dari luar (mis. setelah submit sukses), ikut kosongkan pilihan.
  useEffect(() => {
    if (value === "") setSelections({});
  }, [value]);

  const byParent = useMemo(() => {
    const map = new Map<string | null, AssetNode[]>();
    for (const a of assets ?? []) {
      const key = a.parent_id ?? null;
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(a);
    }
    for (const list of map.values()) list.sort((a, b) => a.name.localeCompare(b.name));
    return map;
  }, [assets]);

  function optionsForLevelIndex(levelIdx: number): AssetNode[] {
    if (levelIdx === 0) return byParent.get(null) ?? [];
    const parentLevel = ASSET_LEVEL_ORDER[levelIdx - 1];
    const parentId = selections[parentLevel];
    if (!parentId) return [];
    return byParent.get(parentId) ?? [];
  }

  function handleSelect(levelIdx: number, nodeId: string) {
    const level = ASSET_LEVEL_ORDER[levelIdx];
    // Pilih ulang level ini -> kosongkan semua level di bawahnya (rantai jadi tidak valid lagi).
    const next: Record<string, string> = {};
    for (let i = 0; i < levelIdx; i++) next[ASSET_LEVEL_ORDER[i]] = selections[ASSET_LEVEL_ORDER[i]];
    next[level] = nodeId;
    setSelections(next);

    // Node yang dipilih user adalah node target jadwal (boleh berhenti di level mana pun,
    // mis. langsung di "Equipment" kalau memang belum perlu turun sampai Spare Part).
    onChange(nodeId);
  }

  return (
    <div className="flex flex-wrap gap-2">
      {ASSET_LEVEL_ORDER.map((level, idx) => {
        const options = optionsForLevelIndex(idx);
        const disabled = idx > 0 && !selections[ASSET_LEVEL_ORDER[idx - 1]];
        if (disabled && options.length === 0) return null; // sembunyikan level yg belum relevan
        return (
          <div key={level} className="w-44">
            <label className="mb-1 block text-xs text-gray-500">{ASSET_LEVEL_LABEL[level as AssetLevel]}</label>
            <Select
              value={selections[level] ?? ""}
              onChange={(e) => handleSelect(idx, e.target.value)}
              disabled={disabled}
            >
              <option value="">{disabled ? "-" : "Pilih…"}</option>
              {options.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.name}
                </option>
              ))}
            </Select>
          </div>
        );
      })}
    </div>
  );
}

export default function AdminSchedulesPage() {
  const qc = useQueryClient();
  const [form, setForm] = useState({
    asset_node_id: "",
    template_id: "",
    frequency: "daily",
    shift: "",
    assignMode: "role" as "role" | "user",
    assigned_role: "technician",
    assigned_user_id: "",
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

  // Daftar teknisi di plant ini -- dipakai untuk menugaskan jadwal ke satu orang tertentu,
  // bukan hanya broadcast ke seluruh role technician (lihat assignMode di bawah).
  const { data: technicians } = useQuery({
    queryKey: ["users", "technicians"],
    queryFn: () => usersApi.technicians().then((r) => r.data),
  });

  const assetMap = new Map(assets?.map((a) => [a.id, a]) ?? []);
  const templateMap = new Map(templates?.map((t) => [t.id, t]) ?? []);
  const technicianMap = new Map(technicians?.map((t) => [t.id, t.full_name]) ?? []);

  // Label jalur lengkap suatu node, mis. "INTAKE / FINE INTAKE / Blower Fan - BF 111 / Motor".
  function assetPathLabel(assetId: string): string {
    const names: string[] = [];
    let cur = assetMap.get(assetId);
    while (cur) {
      names.unshift(cur.name);
      cur = cur.parent_id ? assetMap.get(cur.parent_id) : undefined;
    }
    return names.join(" / ");
  }

  const create = useMutation({
    mutationFn: () =>
      schedulesApi.create({
        asset_node_id: form.asset_node_id,
        template_id: form.template_id,
        frequency: form.frequency,
        shift: form.shift || undefined,
        assigned_role: form.assignMode === "role" ? form.assigned_role : undefined,
        assigned_user_id: form.assignMode === "user" ? form.assigned_user_id : undefined,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["schedules"] });
      setForm((f) => ({ ...f, asset_node_id: "", template_id: "", assigned_user_id: "" }));
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => schedulesApi.remove(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["schedules"] }),
  });

  const canSubmit =
    !!form.asset_node_id &&
    !!form.template_id &&
    (form.assignMode === "role" || !!form.assigned_user_id) &&
    !create.isPending;

  return (
    <PageShell title="Jadwal Inspeksi">
      <Card className="mb-6">
        <CardContent>
          <div className="mb-3 text-sm font-medium text-gray-900">Buat Jadwal Baru</div>

          <div className="mb-3">
            <div className="mb-1 text-xs text-gray-500">
              Equipment / Spare Part yang diinspeksi <span className="text-red-500">*</span>
            </div>
            <CascadingAssetPicker
              assets={assets}
              value={form.asset_node_id}
              onChange={(id) => setForm((f) => ({ ...f, asset_node_id: id }))}
            />
            {form.asset_node_id && (
              <p className="mt-1 text-xs text-gray-400">Dipilih: {assetPathLabel(form.asset_node_id)}</p>
            )}
          </div>

          <div className="flex flex-wrap items-end gap-3">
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
            <div className="w-44">
              <label className="mb-1 block text-xs text-gray-500">Ditugaskan ke</label>
              <Select
                value={form.assignMode}
                onChange={(e) =>
                  setForm((f) => ({ ...f, assignMode: e.target.value as "role" | "user", assigned_user_id: "" }))
                }
              >
                <option value="role">Semua technician (broadcast)</option>
                <option value="user">Teknisi tertentu…</option>
              </Select>
            </div>
            {form.assignMode === "user" && (
              <div className="w-52">
                <label className="mb-1 block text-xs text-gray-500">Pilih teknisi</label>
                <Select
                  value={form.assigned_user_id}
                  onChange={(e) => setForm((f) => ({ ...f, assigned_user_id: e.target.value }))}
                >
                  <option value="">Pilih teknisi…</option>
                  {technicians?.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.full_name}
                    </option>
                  ))}
                </Select>
                {technicians?.length === 0 && (
                  <p className="mt-1 text-xs text-amber-600">Belum ada teknisi aktif di plant ini.</p>
                )}
              </div>
            )}
            <Button onClick={() => create.mutate()} disabled={!canSubmit}>
              {create.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
              Buat
            </Button>
          </div>
          <p className="mt-2 text-xs text-gray-400">
            Task harian dibuat otomatis oleh job Celery mengikuti jadwal ini (lihat backend
            app/services/scheduling.py) — bukan seketika saat jadwal dibuat. Jadwal yang ditugaskan
            ke teknisi tertentu hanya membuat task untuk teknisi tsb; broadcast membuat task untuk
            semua technician aktif di plant ini. Anda boleh menugaskan inspeksi berhenti di level
            mana pun (mis. langsung di Equipment) atau turun sampai Spare Part spesifik.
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
                  <div className="text-sm font-medium text-gray-900">{assetPathLabel(s.asset_node_id)}</div>
                  <div className="text-xs text-gray-500">
                    {templateMap.get(s.template_id)?.name ?? s.template_id} · {s.frequency}
                    {s.shift && ` · Shift ${s.shift}`}
                    {" · "}
                    {s.assigned_user_id
                      ? `Teknisi: ${technicianMap.get(s.assigned_user_id) ?? s.assigned_user_id}`
                      : `Role: ${s.assigned_role ?? "technician"} (semua)`}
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
