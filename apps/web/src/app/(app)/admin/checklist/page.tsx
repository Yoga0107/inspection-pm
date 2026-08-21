"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { checklistApi, checklistTemplatesApi } from "@/lib/endpoints/domain";
import { PageShell } from "@/components/page-shell";
import { Card, CardContent, CardHeader, Input, Select, Badge } from "@/components/ui/base";
import { Button } from "@/components/ui/button";
import { Plus, Trash2, Pencil, SlidersHorizontal, Loader2, X, Check } from "lucide-react";
import type { InputType, ThresholdBand, ThresholdOperator } from "@/types";
import { ASSET_LEVEL_ORDER, ASSET_LEVEL_LABEL } from "@/types";

const INPUT_TYPES: InputType[] = ["boolean", "numeric", "dropdown", "text", "photo"];

function ThresholdEditor({ itemId, onClose }: { itemId: string; onClose: () => void }) {
  const qc = useQueryClient();
  const { data: thresholds } = useQuery({
    queryKey: ["thresholds", itemId],
    queryFn: () => checklistApi.getThresholds(itemId).then((r) => r.data),
  });

  const [rows, setRows] = useState<
    { band: ThresholdBand; operator: ThresholdOperator; min_value: string; max_value: string; boolean_expected_value: string }[]
  >([]);

  useMemo(() => {
    if (thresholds && rows.length === 0 && thresholds.length > 0) {
      setRows(
        thresholds.map((t) => ({
          band: t.band,
          operator: t.operator,
          min_value: t.min_value?.toString() ?? "",
          max_value: t.max_value?.toString() ?? "",
          boolean_expected_value: t.boolean_expected_value === null ? "" : String(t.boolean_expected_value),
        }))
      );
    }
  }, [thresholds]); // eslint-disable-line react-hooks/exhaustive-deps

  const save = useMutation({
    mutationFn: () =>
      checklistApi.replaceThresholds(
        itemId,
        rows.map((r) => ({
          band: r.band,
          operator: r.operator,
          min_value: r.min_value === "" ? null : Number(r.min_value),
          max_value: r.max_value === "" ? null : Number(r.max_value),
          boolean_expected_value: r.boolean_expected_value === "" ? null : r.boolean_expected_value === "true",
        }))
      ),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["thresholds", itemId] });
      onClose();
    },
  });

  function addRow() {
    setRows((prev) => [
      ...prev,
      { band: "normal", operator: "between", min_value: "", max_value: "", boolean_expected_value: "" },
    ]);
  }

  return (
    <div className="mt-3 space-y-2 rounded-lg bg-gray-50 p-3">
      {rows.map((row, idx) => (
        <div key={idx} className="flex flex-wrap items-center gap-2">
          <Select
            className="w-40"
            value={row.band}
            onChange={(e) => {
              const v = e.target.value as ThresholdBand;
              setRows((prev) => prev.map((r, i) => (i === idx ? { ...r, band: v } : r)));
            }}
          >
            <option value="normal">Normal</option>
            <option value="critical">Critical</option>
            <option value="super_critical">Super Critical</option>
          </Select>
          <Select
            className="w-32"
            value={row.operator}
            onChange={(e) => {
              const v = e.target.value as ThresholdOperator;
              setRows((prev) => prev.map((r, i) => (i === idx ? { ...r, operator: v } : r)));
            }}
          >
            <option value="between">between</option>
            <option value="gt">gt</option>
            <option value="gte">gte</option>
            <option value="lt">lt</option>
            <option value="lte">lte</option>
            <option value="eq">eq (boolean)</option>
          </Select>
          {row.operator === "eq" ? (
            <Select
              className="w-32"
              value={row.boolean_expected_value}
              onChange={(e) =>
                setRows((prev) => prev.map((r, i) => (i === idx ? { ...r, boolean_expected_value: e.target.value } : r)))
              }
            >
              <option value="">expected…</option>
              <option value="true">Ya (true)</option>
              <option value="false">Tidak (false)</option>
            </Select>
          ) : (
            <>
              <Input
                type="number"
                placeholder="min"
                className="w-24"
                value={row.min_value}
                onChange={(e) => setRows((prev) => prev.map((r, i) => (i === idx ? { ...r, min_value: e.target.value } : r)))}
              />
              <Input
                type="number"
                placeholder="max"
                className="w-24"
                value={row.max_value}
                onChange={(e) => setRows((prev) => prev.map((r, i) => (i === idx ? { ...r, max_value: e.target.value } : r)))}
              />
            </>
          )}
          <button
            onClick={() => setRows((prev) => prev.filter((_, i) => i !== idx))}
            className="text-gray-400 hover:text-red-600"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      ))}
      <div className="flex gap-2 pt-1">
        <Button size="sm" variant="outline" onClick={addRow}>
          <Plus className="h-4 w-4" /> Tambah Pita
        </Button>
        <Button size="sm" onClick={() => save.mutate()} disabled={save.isPending}>
          {save.isPending && <Loader2 className="h-4 w-4 animate-spin" />} Simpan
        </Button>
        <Button size="sm" variant="ghost" onClick={onClose}>
          Tutup
        </Button>
      </div>
    </div>
  );
}

function ItemEditor({
  item,
  onClose,
}: {
  item: { id: string; label: string; unit: string | null; is_required: boolean; input_type: InputType; options: { choices?: string[] } | null };
  onClose: () => void;
}) {
  const qc = useQueryClient();
  const [label, setLabel] = useState(item.label);
  const [unit, setUnit] = useState(item.unit ?? "");
  const [isRequired, setIsRequired] = useState(item.is_required);
  const [choices, setChoices] = useState(item.options?.choices?.join(", ") ?? "");

  const save = useMutation({
    mutationFn: () =>
      checklistApi.updateItem(item.id, {
        label,
        unit: item.input_type === "numeric" ? unit || null : undefined,
        is_required: isRequired,
        options: item.input_type === "dropdown" ? { choices: choices.split(",").map((c) => c.trim()).filter(Boolean) } : undefined,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["checklist-items", "all"] });
      onClose();
    },
  });

  return (
    <div className="mt-3 space-y-2 rounded-lg bg-gray-50 p-3">
      <div className="flex flex-wrap items-end gap-2">
        <div className="min-w-[200px] flex-1">
          <label className="mb-1 block text-xs text-gray-500">Label</label>
          <Input value={label} onChange={(e) => setLabel(e.target.value)} />
        </div>
        {item.input_type === "numeric" && (
          <div className="w-28">
            <label className="mb-1 block text-xs text-gray-500">Satuan</label>
            <Input value={unit} onChange={(e) => setUnit(e.target.value)} placeholder="mm/s" />
          </div>
        )}
        {item.input_type === "dropdown" && (
          <div className="min-w-[200px] flex-1">
            <label className="mb-1 block text-xs text-gray-500">Pilihan (pisah koma)</label>
            <Input value={choices} onChange={(e) => setChoices(e.target.value)} />
          </div>
        )}
        <label className="mb-2 flex items-center gap-1.5 text-xs text-gray-600">
          <input type="checkbox" checked={isRequired} onChange={(e) => setIsRequired(e.target.checked)} />
          Wajib diisi
        </label>
      </div>
      <div className="flex gap-2">
        <Button size="sm" onClick={() => save.mutate()} disabled={!label || save.isPending}>
          {save.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />} Simpan
        </Button>
        <Button size="sm" variant="ghost" onClick={onClose}>
          <X className="h-4 w-4" /> Batal
        </Button>
      </div>
    </div>
  );
}

function TemplateEditor({
  template,
  onClose,
}: {
  template: { id: string; name: string; asset_type: string; applies_to_level: string; is_active: boolean };
  onClose: () => void;
}) {
  const qc = useQueryClient();
  const [name, setName] = useState(template.name);
  const [assetType, setAssetType] = useState(template.asset_type);
  const [level, setLevel] = useState(template.applies_to_level);
  const [isActive, setIsActive] = useState(template.is_active);

  const save = useMutation({
    mutationFn: () =>
      checklistTemplatesApi.update(template.id, {
        name,
        asset_type: assetType,
        applies_to_level: level,
        is_active: isActive,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["checklist-templates"] });
      onClose();
    },
  });

  return (
    <div className="flex flex-wrap items-end gap-2 border-b border-gray-100 p-4">
      <div className="min-w-[180px] flex-1">
        <label className="mb-1 block text-xs text-gray-500">Nama template</label>
        <Input value={name} onChange={(e) => setName(e.target.value)} />
      </div>
      <div className="w-40">
        <label className="mb-1 block text-xs text-gray-500">Tipe aset</label>
        <Input value={assetType} onChange={(e) => setAssetType(e.target.value)} placeholder="pump" />
      </div>
      <div className="w-40">
        <label className="mb-1 block text-xs text-gray-500">Level equipment</label>
        <Select value={level} onChange={(e) => setLevel(e.target.value)}>
          {ASSET_LEVEL_ORDER.map((l) => (
            <option key={l} value={l}>
              {ASSET_LEVEL_LABEL[l]}
            </option>
          ))}
        </Select>
      </div>
      <label className="mb-2 flex items-center gap-1.5 text-xs text-gray-600">
        <input type="checkbox" checked={isActive} onChange={(e) => setIsActive(e.target.checked)} />
        Aktif
      </label>
      <Button size="sm" onClick={() => save.mutate()} disabled={!name || !assetType || save.isPending}>
        {save.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />} Simpan
      </Button>
      <Button size="sm" variant="ghost" onClick={onClose}>
        <X className="h-4 w-4" /> Batal
      </Button>
    </div>
  );
}

export default function AdminChecklistPage() {
  const qc = useQueryClient();
  const [thresholdItemId, setThresholdItemId] = useState<string | null>(null);
  const [editItemId, setEditItemId] = useState<string | null>(null);
  const [editTemplateId, setEditTemplateId] = useState<string | null>(null);
  const [newItem, setNewItem] = useState<Record<string, { label: string; input_type: InputType; unit: string; choices: string }>>({});
  const [newTemplate, setNewTemplate] = useState({ name: "", asset_type: "", applies_to_level: "equipment" });
  const [showNewTemplateForm, setShowNewTemplateForm] = useState(false);

  const { data: templates } = useQuery({
    queryKey: ["checklist-templates"],
    queryFn: () => checklistTemplatesApi.list().then((r) => r.data),
  });

  const { data: items } = useQuery({
    queryKey: ["checklist-items", "all"],
    queryFn: () => checklistApi.listItems().then((r) => r.data),
  });

  const createTemplate = useMutation({
    mutationFn: () =>
      checklistTemplatesApi.create({
        name: newTemplate.name,
        asset_type: newTemplate.asset_type,
        applies_to_level: newTemplate.applies_to_level,
        is_active: true,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["checklist-templates"] });
      setNewTemplate({ name: "", asset_type: "", applies_to_level: "equipment" });
      setShowNewTemplateForm(false);
    },
  });

  const removeTemplate = useMutation({
    mutationFn: (id: string) => checklistTemplatesApi.remove(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["checklist-templates"] }),
  });

  const createItem = useMutation({
    mutationFn: (templateId: string) => {
      const form = newItem[templateId];
      return checklistApi.createItem({
        template_id: templateId,
        label: form.label,
        input_type: form.input_type,
        unit: form.unit || null,
        options: form.input_type === "dropdown" && form.choices ? { choices: form.choices.split(",").map((c) => c.trim()) } : null,
        is_required: true,
      });
    },
    onSuccess: (_res, templateId) => {
      qc.invalidateQueries({ queryKey: ["checklist-items", "all"] });
      setNewItem((prev) => ({ ...prev, [templateId]: { label: "", input_type: "boolean", unit: "", choices: "" } }));
    },
  });

  const removeItem = useMutation({
    mutationFn: (id: string) => checklistApi.removeItem(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["checklist-items", "all"] }),
  });

  return (
    <PageShell title="Master Checklist & Threshold">
      <Card className="mb-6">
        <CardContent>
          {!showNewTemplateForm ? (
            <Button size="sm" onClick={() => setShowNewTemplateForm(true)}>
              <Plus className="h-4 w-4" /> Buat Checklist Template Baru
            </Button>
          ) : (
            <div className="space-y-3">
              <div className="text-sm font-medium text-gray-900">Checklist Template Baru</div>
              <div className="flex flex-wrap items-end gap-2">
                <div className="min-w-[200px] flex-1">
                  <label className="mb-1 block text-xs text-gray-500">Nama template</label>
                  <Input
                    value={newTemplate.name}
                    onChange={(e) => setNewTemplate((f) => ({ ...f, name: e.target.value }))}
                    placeholder="Inspeksi Harian Pompa"
                  />
                </div>
                <div className="w-40">
                  <label className="mb-1 block text-xs text-gray-500">Tipe aset</label>
                  <Input
                    value={newTemplate.asset_type}
                    onChange={(e) => setNewTemplate((f) => ({ ...f, asset_type: e.target.value }))}
                    placeholder="pump"
                  />
                </div>
                <div className="w-40">
                  <label className="mb-1 block text-xs text-gray-500">Level equipment</label>
                  <Select
                    value={newTemplate.applies_to_level}
                    onChange={(e) => setNewTemplate((f) => ({ ...f, applies_to_level: e.target.value }))}
                  >
                    {ASSET_LEVEL_ORDER.map((l) => (
                      <option key={l} value={l}>
                        {ASSET_LEVEL_LABEL[l]}
                      </option>
                    ))}
                  </Select>
                </div>
                <Button
                  size="sm"
                  onClick={() => createTemplate.mutate()}
                  disabled={!newTemplate.name || !newTemplate.asset_type || createTemplate.isPending}
                >
                  {createTemplate.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
                  Buat
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setShowNewTemplateForm(false)}>
                  Batal
                </Button>
              </div>
              {createTemplate.isError && (
                <p className="text-xs text-red-600">Gagal membuat template. Pastikan Anda login sebagai Planner/Manager plant tertentu (bukan corporate).</p>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {!templates || templates.length === 0 ? (
        <div className="rounded-xl border border-dashed border-gray-300 p-10 text-center text-sm text-gray-500">
          Belum ada checklist template. Buat template baru lewat tombol di atas.
        </div>
      ) : (
        <div className="space-y-6">
          {templates.map((tpl) => {
            const tplItems = items?.filter((i) => i.template_id === tpl.id) ?? [];
            const form = newItem[tpl.id] ?? { label: "", input_type: "boolean" as InputType, unit: "", choices: "" };
            return (
              <Card key={tpl.id}>
                {editTemplateId === tpl.id ? (
                  <TemplateEditor template={tpl} onClose={() => setEditTemplateId(null)} />
                ) : (
                  <CardHeader className="flex items-center justify-between">
                    <div>
                      <div className="font-semibold text-gray-900">{tpl.name}</div>
                      <div className="text-xs text-gray-500">{tpl.asset_type} · {tpl.applies_to_level} · v{tpl.version}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant={tpl.is_active ? "normal" : "default"}>{tpl.is_active ? "Aktif" : "Nonaktif"}</Badge>
                      <Button size="sm" variant="outline" onClick={() => setEditTemplateId(tpl.id)}>
                        <Pencil className="h-3.5 w-3.5" />
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => {
                          if (confirm(`Hapus template "${tpl.name}" beserta seluruh itemnya dari daftar aktif?`)) {
                            removeTemplate.mutate(tpl.id);
                          }
                        }}
                      >
                        <Trash2 className="h-3.5 w-3.5 text-red-500" />
                      </Button>
                    </div>
                  </CardHeader>
                )}
                <CardContent className="space-y-3">
                  {tplItems.map((item) => (
                    <div key={item.id} className="rounded-lg border border-gray-100 p-3">
                      <div className="flex items-center justify-between">
                        <div>
                          <span className="font-medium text-gray-900">{item.label}</span>{" "}
                          <span className="text-xs text-gray-400">
                            ({item.input_type}{item.unit ? `, ${item.unit}` : ""}{!item.is_required ? ", opsional" : ""})
                          </span>
                        </div>
                        <div className="flex gap-2">
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => {
                              setEditItemId(editItemId === item.id ? null : item.id);
                              setThresholdItemId(null);
                            }}
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </Button>
                          {(item.input_type === "numeric" || item.input_type === "boolean") && (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => {
                                setThresholdItemId(thresholdItemId === item.id ? null : item.id);
                                setEditItemId(null);
                              }}
                            >
                              <SlidersHorizontal className="h-3.5 w-3.5" /> Threshold
                            </Button>
                          )}
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => {
                              if (confirm(`Hapus item "${item.label}"?`)) removeItem.mutate(item.id);
                            }}
                          >
                            <Trash2 className="h-3.5 w-3.5 text-red-500" />
                          </Button>
                        </div>
                      </div>
                      {editItemId === item.id && <ItemEditor item={item} onClose={() => setEditItemId(null)} />}
                      {thresholdItemId === item.id && (
                        <ThresholdEditor itemId={item.id} onClose={() => setThresholdItemId(null)} />
                      )}
                    </div>
                  ))}

                  <div className="flex flex-wrap items-end gap-2 rounded-lg bg-gray-50 p-3">
                    <div className="flex-1 min-w-[160px]">
                      <label className="mb-1 block text-xs text-gray-500">Label item baru</label>
                      <Input
                        value={form.label}
                        onChange={(e) => setNewItem((prev) => ({ ...prev, [tpl.id]: { ...form, label: e.target.value } }))}
                      />
                    </div>
                    <div className="w-36">
                      <label className="mb-1 block text-xs text-gray-500">Tipe input</label>
                      <Select
                        value={form.input_type}
                        onChange={(e) =>
                          setNewItem((prev) => ({ ...prev, [tpl.id]: { ...form, input_type: e.target.value as InputType } }))
                        }
                      >
                        {INPUT_TYPES.map((t) => (
                          <option key={t} value={t}>
                            {t}
                          </option>
                        ))}
                      </Select>
                    </div>
                    {form.input_type === "numeric" && (
                      <div className="w-28">
                        <label className="mb-1 block text-xs text-gray-500">Satuan</label>
                        <Input
                          value={form.unit}
                          onChange={(e) => setNewItem((prev) => ({ ...prev, [tpl.id]: { ...form, unit: e.target.value } }))}
                          placeholder="mm/s"
                        />
                      </div>
                    )}
                    {form.input_type === "dropdown" && (
                      <div className="flex-1 min-w-[160px]">
                        <label className="mb-1 block text-xs text-gray-500">Pilihan (pisah koma)</label>
                        <Input
                          value={form.choices}
                          onChange={(e) => setNewItem((prev) => ({ ...prev, [tpl.id]: { ...form, choices: e.target.value } }))}
                          placeholder="Baik, Perlu perhatian, Rusak"
                        />
                      </div>
                    )}
                    <Button
                      size="sm"
                      onClick={() => createItem.mutate(tpl.id)}
                      disabled={!form.label || createItem.isPending}
                    >
                      <Plus className="h-4 w-4" /> Tambah
                    </Button>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </PageShell>
  );
}
