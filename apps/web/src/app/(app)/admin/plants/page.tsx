"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { plantsApi } from "@/lib/endpoints/core";
import { PageShell } from "@/components/page-shell";
import { RequireRole } from "@/components/require-role";
import { Card, CardContent, Input, Badge } from "@/components/ui/base";
import { Button } from "@/components/ui/button";
import { Building2, Plus, Loader2 } from "lucide-react";

function AdminPlantsContent() {
  const qc = useQueryClient();
  const [form, setForm] = useState({ code: "", name: "", timezone: "Asia/Jakarta", address: "" });

  const { data: plants, isLoading } = useQuery({
    queryKey: ["plants"],
    queryFn: () => plantsApi.list().then((r) => r.data),
  });

  const create = useMutation({
    mutationFn: () => plantsApi.create(form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["plants"] });
      setForm({ code: "", name: "", timezone: "Asia/Jakarta", address: "" });
    },
  });

  const toggleActive = useMutation({
    mutationFn: ({ id, isActive }: { id: string; isActive: boolean }) =>
      plantsApi.update(id, { is_active: isActive }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["plants"] }),
  });

  return (
    <PageShell title="Manajemen Plant">
      <Card className="mb-6">
        <CardContent>
          <div className="mb-3 text-sm font-medium text-gray-900">Buat Plant Baru</div>
          <div className="flex flex-wrap items-end gap-3">
            <div className="w-32">
              <label className="mb-1 block text-xs text-gray-500">Kode</label>
              <Input value={form.code} onChange={(e) => setForm((f) => ({ ...f, code: e.target.value }))} placeholder="PLANT-C" />
            </div>
            <div className="min-w-[200px] flex-1">
              <label className="mb-1 block text-xs text-gray-500">Nama</label>
              <Input value={form.name} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} placeholder="Plant C - Bandung" />
            </div>
            <div className="w-40">
              <label className="mb-1 block text-xs text-gray-500">Timezone</label>
              <Input value={form.timezone} onChange={(e) => setForm((f) => ({ ...f, timezone: e.target.value }))} />
            </div>
            <div className="min-w-[200px] flex-1">
              <label className="mb-1 block text-xs text-gray-500">Alamat (opsional)</label>
              <Input value={form.address} onChange={(e) => setForm((f) => ({ ...f, address: e.target.value }))} />
            </div>
            <Button onClick={() => create.mutate()} disabled={!form.code || !form.name || create.isPending}>
              {create.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
              Buat Plant
            </Button>
          </div>
          {create.isError && <p className="mt-2 text-xs text-red-600">Gagal membuat plant. Cek kode plant belum dipakai.</p>}
        </CardContent>
      </Card>

      {isLoading ? (
        <div className="text-sm text-gray-500">Memuat daftar plant…</div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {plants?.map((p) => (
            <Card key={p.id}>
              <CardContent className="flex items-start gap-3">
                <Building2 className="mt-0.5 h-5 w-5 shrink-0 text-brand-600" />
                <div className="flex-1">
                  <div className="font-medium text-gray-900">{p.name}</div>
                  <div className="text-xs text-gray-500">{p.code} · {p.timezone}</div>
                  {p.address && <div className="mt-1 text-xs text-gray-400">{p.address}</div>}
                </div>
                <div className="flex flex-col items-end gap-2">
                  <Badge variant={p.is_active ? "normal" : "default"}>{p.is_active ? "Aktif" : "Nonaktif"}</Badge>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => toggleActive.mutate({ id: p.id, isActive: !p.is_active })}
                    disabled={toggleActive.isPending}
                  >
                    {p.is_active ? "Nonaktifkan" : "Aktifkan"}
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </PageShell>
  );
}

export default function AdminPlantsPage() {
  return (
    <RequireRole roles={["superadmin"]}>
      <AdminPlantsContent />
    </RequireRole>
  );
}