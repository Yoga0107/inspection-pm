"use client";

import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { schedulesApi, checklistTemplatesApi } from "@/lib/endpoints/domain";
import { assetsApi } from "@/lib/endpoints/assets";
import { usersApi } from "@/lib/endpoints/users";
import { PageShell } from "@/components/page-shell";
import { Card, CardContent, Input, Select, Badge } from "@/components/ui/base";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import {
  Plus,
  Trash2,
  Loader2,
  ChevronRight,
  X,
  Search,
  ClipboardList,
  Wrench,
  User,
  Users,
  CalendarClock,
  Check,
} from "lucide-react";
import { ASSET_LEVEL_LABEL, ASSET_LEVEL_ORDER, type AssetLevel, type AssetNode, type Schedule } from "@/types";

const FREQUENCY_LABEL: Record<string, string> = {
  daily: "Harian",
  weekly: "Mingguan (Senin)",
  monthly: "Bulanan (tgl 1)",
};

/**
 * Breadcrumb drill-down picker: hanya SATU dropdown aktif dalam satu waktu
 * (level yang sedang dipilih user), level yang sudah dipilih tampil sebagai
 * chip breadcrumb yang bisa diklik untuk kembali & ganti pilihan. Ini jauh
 * lebih ringkas & ramah-mobile dibanding 6 dropdown berjejer sekaligus.
 */
function AssetDrilldownPicker({
  assets,
  value,
  onChange,
}: {
  assets: AssetNode[] | undefined;
  value: string;
  onChange: (assetNodeId: string) => void;
}) {
  const [selections, setSelections] = useState<Record<string, string>>({});
  const [search, setSearch] = useState("");

  useEffect(() => {
    if (value === "") setSelections({});
  }, [value]);

  const byId = useMemo(() => new Map(assets?.map((a) => [a.id, a]) ?? []), [assets]);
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

  // Index level yang sedang aktif dipilih (level pertama yang belum ada pilihannya).
  const activeLevelIdx = ASSET_LEVEL_ORDER.findIndex((lvl) => !selections[lvl]);
  const finished = activeLevelIdx === -1;

  function optionsFor(levelIdx: number): AssetNode[] {
    if (levelIdx === 0) return byParent.get(null) ?? [];
    const parentId = selections[ASSET_LEVEL_ORDER[levelIdx - 1]];
    return parentId ? byParent.get(parentId) ?? [] : [];
  }

  const currentOptions = finished ? [] : optionsFor(activeLevelIdx);
  const filteredOptions = search
    ? currentOptions.filter((o) => o.name.toLowerCase().includes(search.toLowerCase()))
    : currentOptions;

  function pick(levelIdx: number, node: AssetNode) {
    const next: Record<string, string> = {};
    for (let i = 0; i < levelIdx; i++) next[ASSET_LEVEL_ORDER[i]] = selections[ASSET_LEVEL_ORDER[i]];
    next[ASSET_LEVEL_ORDER[levelIdx]] = node.id;
    setSelections(next);
    setSearch("");
    onChange(node.id);
  }

  function backTo(levelIdx: number) {
    // Klik breadcrumb level tertentu -> mundur ke level itu (bebas pilih ulang dari sana).
    const next: Record<string, string> = {};
    for (let i = 0; i < levelIdx; i++) next[ASSET_LEVEL_ORDER[i]] = selections[ASSET_LEVEL_ORDER[i]];
    setSelections(next);
    setSearch("");
    onChange("");
  }

  function reset() {
    setSelections({});
    setSearch("");
    onChange("");
  }

  const breadcrumbLevels = ASSET_LEVEL_ORDER.map((lvl, i) => ({ lvl, i, id: selections[lvl] })).filter((b) => b.id);

  return (
    <div className="rounded-xl border border-gray-200 bg-white">
      {/* Breadcrumb jalur yang sudah dipilih */}
      {breadcrumbLevels.length > 0 && (
        <div className="flex flex-wrap items-center gap-1 border-b border-gray-100 bg-gray-50/70 px-3 py-2">
          {breadcrumbLevels.map(({ lvl, i, id }, idx) => (
            <div key={lvl} className="flex items-center gap-1">
              {idx > 0 && <ChevronRight className="h-3.5 w-3.5 text-gray-300" />}
              <button
                type="button"
                onClick={() => backTo(i)}
                className="rounded-full bg-white px-2.5 py-1 text-xs font-medium text-gray-700 shadow-sm ring-1 ring-gray-200 hover:bg-brand-50 hover:text-brand-700 hover:ring-brand-300"
                title={`Ganti pilihan ${ASSET_LEVEL_LABEL[lvl as AssetLevel]}`}
              >
                {byId.get(id)?.name ?? id}
              </button>
            </div>
          ))}
          <button
            type="button"
            onClick={reset}
            className="ml-1 flex items-center gap-0.5 rounded-full px-2 py-1 text-xs text-gray-400 hover:bg-gray-100 hover:text-gray-600"
          >
            <X className="h-3 w-3" /> Reset
          </button>
        </div>
      )}

      {/* Panel pemilihan level aktif, atau ringkasan kalau sudah selesai */}
      {finished ? (
        <div className="flex items-center gap-2 px-3 py-3 text-sm text-green-700">
          <Check className="h-4 w-4 shrink-0" />
          <span>
            Target inspeksi dipilih sampai level <strong>{ASSET_LEVEL_LABEL[ASSET_LEVEL_ORDER[ASSET_LEVEL_ORDER.length - 1]]}</strong>.
          </span>
          <button type="button" onClick={reset} className="ml-auto text-xs font-medium text-brand-600 hover:underline">
            Ganti
          </button>
        </div>
      ) : (
        <div className="p-3">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs font-medium text-gray-500">
              Pilih {ASSET_LEVEL_LABEL[ASSET_LEVEL_ORDER[activeLevelIdx] as AssetLevel]}
            </span>
            {currentOptions.length > 4 && (
              <div className="relative w-40">
                <Search className="pointer-events-none absolute left-2 top-1.5 h-3.5 w-3.5 text-gray-400" />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Cari…"
                  className="w-full rounded-md border border-gray-200 py-1 pl-7 pr-2 text-xs focus:border-brand-500 focus:outline-none"
                />
              </div>
            )}
          </div>

          {currentOptions.length === 0 ? (
            <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-700">
              Belum ada node "{ASSET_LEVEL_LABEL[ASSET_LEVEL_ORDER[activeLevelIdx] as AssetLevel]}" di bawah pilihan ini.
              {activeLevelIdx > 0
                ? " Anda bisa berhenti di level sebelumnya dengan menekan breadcrumb, lalu klik \"Gunakan level ini\" di bawah."
                : " Tambahkan equipment tree terlebih dahulu."}
            </p>
          ) : (
            <div className="grid max-h-56 grid-cols-2 gap-1.5 overflow-y-auto sm:grid-cols-3">
              {filteredOptions.map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => pick(activeLevelIdx, opt)}
                  className="truncate rounded-lg border border-gray-200 px-2.5 py-2 text-left text-sm text-gray-700 hover:border-brand-400 hover:bg-brand-50 hover:text-brand-700"
                  title={opt.name}
                >
                  {opt.name}
                </button>
              ))}
            </div>
          )}

          {/* Kalau sudah punya minimal 1 level terpilih, izinkan berhenti di level ini
              (tidak wajib turun sampai Spare Part -- mis. inspeksi cukup di level Equipment). */}
          {activeLevelIdx > 0 && (
            <button
              type="button"
              onClick={() => onChange(selections[ASSET_LEVEL_ORDER[activeLevelIdx - 1]])}
              className="mt-2 text-xs font-medium text-brand-600 hover:underline"
            >
              Gunakan level "{ASSET_LEVEL_LABEL[ASSET_LEVEL_ORDER[activeLevelIdx - 1] as AssetLevel]}" ini saja (tidak perlu turun lebih dalam)
            </button>
          )}
        </div>
      )}
    </div>
  );
}

function NewScheduleModal({
  open,
  onClose,
  assets,
  templates,
  technicians,
}: {
  open: boolean;
  onClose: () => void;
  assets: AssetNode[] | undefined;
  templates: { id: string; name: string }[] | undefined;
  technicians: { id: string; full_name: string }[] | undefined;
}) {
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

  useEffect(() => {
    if (open) setForm({ asset_node_id: "", template_id: "", frequency: "daily", shift: "", assignMode: "role", assigned_role: "technician", assigned_user_id: "" });
  }, [open]);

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
      onClose();
    },
  });

  const canSubmit = !!form.asset_node_id && !!form.template_id && (form.assignMode === "role" || !!form.assigned_user_id);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-40 flex items-stretch justify-end bg-black/30" onClick={onClose}>
      <div
        className="flex h-full w-full max-w-lg flex-col overflow-y-auto bg-white shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-gray-100 px-5 py-4">
          <div>
            <h2 className="text-base font-semibold text-gray-900">Jadwal Inspeksi Baru</h2>
            <p className="text-xs text-gray-500">Tentukan target, checklist, dan penanggung jawab.</p>
          </div>
          <button onClick={onClose} className="rounded-lg p-1.5 text-gray-400 hover:bg-gray-100 hover:text-gray-600">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-5 px-5 py-5">
          <div>
            <label className="mb-1.5 flex items-center gap-1.5 text-sm font-medium text-gray-700">
              <Wrench className="h-4 w-4 text-gray-400" /> Target inspeksi
            </label>
            <AssetDrilldownPicker
              assets={assets}
              value={form.asset_node_id}
              onChange={(id) => setForm((f) => ({ ...f, asset_node_id: id }))}
            />
          </div>

          <div>
            <label className="mb-1.5 flex items-center gap-1.5 text-sm font-medium text-gray-700">
              <ClipboardList className="h-4 w-4 text-gray-400" /> Checklist template
            </label>
            <Select value={form.template_id} onChange={(e) => setForm((f) => ({ ...f, template_id: e.target.value }))}>
              <option value="">Pilih template…</option>
              {templates?.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </Select>
            {templates?.length === 0 && (
              <p className="mt-1 text-xs text-amber-600">Belum ada checklist template — buat dulu di halaman Master Checklist.</p>
            )}
          </div>

          <div>
            <label className="mb-1.5 flex items-center gap-1.5 text-sm font-medium text-gray-700">
              <CalendarClock className="h-4 w-4 text-gray-400" /> Frekuensi &amp; shift
            </label>
            <div className="flex gap-2">
              <Select className="flex-1" value={form.frequency} onChange={(e) => setForm((f) => ({ ...f, frequency: e.target.value }))}>
                <option value="daily">Harian</option>
                <option value="weekly">Mingguan (Senin)</option>
                <option value="monthly">Bulanan (tgl 1)</option>
              </Select>
              <Input
                className="w-32"
                value={form.shift}
                onChange={(e) => setForm((f) => ({ ...f, shift: e.target.value }))}
                placeholder="Shift (opsional)"
              />
            </div>
          </div>

          <div>
            <label className="mb-1.5 flex items-center gap-1.5 text-sm font-medium text-gray-700">
              <Users className="h-4 w-4 text-gray-400" /> Ditugaskan ke
            </label>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setForm((f) => ({ ...f, assignMode: "role", assigned_user_id: "" }))}
                className={cn(
                  "rounded-lg border px-3 py-2.5 text-left text-sm",
                  form.assignMode === "role" ? "border-brand-500 bg-brand-50 text-brand-700" : "border-gray-200 text-gray-600 hover:bg-gray-50"
                )}
              >
                <div className="font-medium">Semua teknisi</div>
                <div className="text-xs opacity-75">Broadcast ke seluruh technician plant ini</div>
              </button>
              <button
                type="button"
                onClick={() => setForm((f) => ({ ...f, assignMode: "user" }))}
                className={cn(
                  "rounded-lg border px-3 py-2.5 text-left text-sm",
                  form.assignMode === "user" ? "border-brand-500 bg-brand-50 text-brand-700" : "border-gray-200 text-gray-600 hover:bg-gray-50"
                )}
              >
                <div className="font-medium">Teknisi tertentu</div>
                <div className="text-xs opacity-75">Pilih satu orang penanggung jawab</div>
              </button>
            </div>
            {form.assignMode === "user" && (
              <div className="mt-2">
                <Select value={form.assigned_user_id} onChange={(e) => setForm((f) => ({ ...f, assigned_user_id: e.target.value }))}>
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
          </div>

          {create.isError && (
            <p className="rounded-lg bg-red-50 px-3 py-2 text-xs text-red-600">
              Gagal membuat jadwal. Pastikan seluruh isian di atas sudah lengkap dan valid.
            </p>
          )}
        </div>

        <div className="flex items-center justify-end gap-2 border-t border-gray-100 px-5 py-4">
          <Button variant="ghost" onClick={onClose}>
            Batal
          </Button>
          <Button onClick={() => create.mutate()} disabled={!canSubmit || create.isPending}>
            {create.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
            Buat Jadwal
          </Button>
        </div>
      </div>
    </div>
  );
}

export default function AdminSchedulesPage() {
  const qc = useQueryClient();
  const [modalOpen, setModalOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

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

  const { data: technicians } = useQuery({
    queryKey: ["users", "technicians"],
    queryFn: () => usersApi.technicians().then((r) => r.data),
  });

  const remove = useMutation({
    mutationFn: (id: string) => schedulesApi.remove(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["schedules"] });
      setConfirmDeleteId(null);
    },
  });

  const assetMap = new Map(assets?.map((a) => [a.id, a]) ?? []);
  const templateMap = new Map(templates?.map((t) => [t.id, t]) ?? []);
  const technicianMap = new Map(technicians?.map((t) => [t.id, t.full_name]) ?? []);

  function assetPathLabel(assetId: string): string {
    const names: string[] = [];
    let cur = assetMap.get(assetId);
    while (cur) {
      names.unshift(cur.name);
      cur = cur.parent_id ? assetMap.get(cur.parent_id) : undefined;
    }
    return names.join(" / ");
  }

  const filtered = (schedules ?? []).filter((s) => {
    if (!query) return true;
    const haystack = `${assetPathLabel(s.asset_node_id)} ${templateMap.get(s.template_id)?.name ?? ""}`.toLowerCase();
    return haystack.includes(query.toLowerCase());
  });

  return (
    <PageShell title="Jadwal Inspeksi">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="relative w-full max-w-xs">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-gray-400" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Cari equipment atau checklist…"
            className="w-full rounded-lg border border-gray-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          />
        </div>
        <Button onClick={() => setModalOpen(true)}>
          <Plus className="h-4 w-4" /> Jadwal Baru
        </Button>
      </div>

      {isLoading ? (
        <div className="flex items-center justify-center py-16 text-sm text-gray-400">
          <Loader2 className="mr-2 h-5 w-5 animate-spin" /> Memuat jadwal…
        </div>
      ) : !schedules || schedules.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center gap-3 py-14 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-full bg-brand-50">
              <CalendarClock className="h-6 w-6 text-brand-500" />
            </div>
            <div>
              <p className="font-medium text-gray-900">Belum ada jadwal inspeksi</p>
              <p className="mt-1 text-sm text-gray-500">Buat jadwal pertama untuk mulai menjadwalkan inspeksi rutin.</p>
            </div>
            <Button onClick={() => setModalOpen(true)}>
              <Plus className="h-4 w-4" /> Jadwal Baru
            </Button>
          </CardContent>
        </Card>
      ) : filtered.length === 0 ? (
        <p className="py-10 text-center text-sm text-gray-500">Tidak ada jadwal yang cocok dengan pencarian "{query}".</p>
      ) : (
        <div className="grid gap-2.5 sm:grid-cols-2 xl:grid-cols-3">
          {filtered.map((s) => (
            <ScheduleCard
              key={s.id}
              schedule={s}
              assetLabel={assetPathLabel(s.asset_node_id)}
              templateName={templateMap.get(s.template_id)?.name ?? "—"}
              assigneeLabel={
                s.assigned_user_id ? technicianMap.get(s.assigned_user_id) ?? "Teknisi" : "Semua teknisi (broadcast)"
              }
              isPendingDelete={confirmDeleteId === s.id}
              onRequestDelete={() => setConfirmDeleteId(s.id)}
              onCancelDelete={() => setConfirmDeleteId(null)}
              onConfirmDelete={() => remove.mutate(s.id)}
              isDeleting={remove.isPending && confirmDeleteId === s.id}
            />
          ))}
        </div>
      )}

      <NewScheduleModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        assets={assets}
        templates={templates}
        technicians={technicians}
      />
    </PageShell>
  );
}

function ScheduleCard({
  schedule,
  assetLabel,
  templateName,
  assigneeLabel,
  isPendingDelete,
  onRequestDelete,
  onCancelDelete,
  onConfirmDelete,
  isDeleting,
}: {
  schedule: Schedule;
  assetLabel: string;
  templateName: string;
  assigneeLabel: string;
  isPendingDelete: boolean;
  onRequestDelete: () => void;
  onCancelDelete: () => void;
  onConfirmDelete: () => void;
  isDeleting: boolean;
}) {
  const pathParts = assetLabel.split(" / ");
  const leafName = pathParts[pathParts.length - 1];
  const parentPath = pathParts.slice(0, -1).join(" / ");

  return (
    <Card className="group relative overflow-hidden">
      <CardContent className="space-y-3">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            {parentPath && <p className="truncate text-xs text-gray-400" title={parentPath}>{parentPath}</p>}
            <p className="truncate font-medium text-gray-900" title={leafName}>
              {leafName}
            </p>
          </div>
          <Badge variant={schedule.is_active ? "normal" : "default"}>{schedule.is_active ? "Aktif" : "Nonaktif"}</Badge>
        </div>

        <div className="flex items-center gap-1.5 text-sm text-gray-600">
          <ClipboardList className="h-3.5 w-3.5 shrink-0 text-gray-400" />
          <span className="truncate">{templateName}</span>
        </div>

        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-gray-500">
          <span className="flex items-center gap-1">
            <CalendarClock className="h-3.5 w-3.5 text-gray-400" />
            {FREQUENCY_LABEL[schedule.frequency] ?? schedule.frequency}
            {schedule.shift ? ` · ${schedule.shift}` : ""}
          </span>
          <span className="flex items-center gap-1">
            {schedule.assigned_user_id ? <User className="h-3.5 w-3.5 text-gray-400" /> : <Users className="h-3.5 w-3.5 text-gray-400" />}
            {assigneeLabel}
          </span>
        </div>

        {isPendingDelete ? (
          <div className="flex items-center gap-2 rounded-lg bg-red-50 px-2.5 py-1.5">
            <span className="flex-1 text-xs text-red-700">Hapus jadwal ini?</span>
            <Button size="sm" variant="danger" onClick={onConfirmDelete} disabled={isDeleting}>
              {isDeleting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Hapus"}
            </Button>
            <Button size="sm" variant="ghost" onClick={onCancelDelete}>
              Batal
            </Button>
          </div>
        ) : (
          <button
            onClick={onRequestDelete}
            className="absolute right-3 top-3 rounded-lg p-1.5 text-gray-300 opacity-0 transition-opacity hover:bg-red-50 hover:text-red-500 group-hover:opacity-100"
            title="Hapus jadwal"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        )}
      </CardContent>
    </Card>
  );
}
