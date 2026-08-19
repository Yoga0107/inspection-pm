"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { usersApi } from "@/lib/endpoints/users";
import { plantsApi } from "@/lib/endpoints/core";
import { PageShell } from "@/components/page-shell";
import { RequireRole } from "@/components/require-role";
import { Card, CardContent, Input, Select, Badge } from "@/components/ui/base";
import { Button } from "@/components/ui/button";
import { Plus, KeyRound, UserX, UserCheck, Loader2 } from "lucide-react";
import type { UserRole } from "@/types";

const ROLE_LABEL: Record<UserRole, string> = {
  technician: "Teknisi",
  supervisor: "Supervisor",
  planner_manager: "Planner / Manager",
  superadmin: "Super Admin",
};

function AdminUsersContent() {
  const qc = useQueryClient();
  const [form, setForm] = useState({
    email: "",
    password: "",
    full_name: "",
    role: "technician" as UserRole,
    plant_id: "",
  });
  const [resetTarget, setResetTarget] = useState<string | null>(null);
  const [resetPassword, setResetPassword] = useState("");

  const { data: users, isLoading } = useQuery({
    queryKey: ["users"],
    queryFn: () => usersApi.list().then((r) => r.data),
  });

  const { data: plants } = useQuery({
    queryKey: ["plants"],
    queryFn: () => plantsApi.list().then((r) => r.data),
  });

  const plantMap = new Map(plants?.map((p) => [p.id, p.name]) ?? []);
  const needsPlant = form.role === "technician" || form.role === "supervisor";

  const create = useMutation({
    mutationFn: () =>
      usersApi.create({
        email: form.email,
        password: form.password,
        full_name: form.full_name,
        role: form.role,
        plant_id: form.role === "superadmin" ? null : form.plant_id || null,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["users"] });
      setForm({ email: "", password: "", full_name: "", role: "technician", plant_id: "" });
    },
  });

  const toggleActive = useMutation({
    mutationFn: ({ id, activate }: { id: string; activate: boolean }) =>
      activate ? usersApi.restore(id) : usersApi.deactivate(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["users"] }),
  });

  const doResetPassword = useMutation({
    mutationFn: () => usersApi.resetPassword(resetTarget!, resetPassword),
    onSuccess: () => {
      setResetTarget(null);
      setResetPassword("");
    },
  });

  return (
    <PageShell title="Manajemen User">
      <Card className="mb-6">
        <CardContent>
          <div className="mb-3 text-sm font-medium text-gray-900">Buat User Baru</div>
          <div className="flex flex-wrap items-end gap-3">
            <div className="min-w-[180px] flex-1">
              <label className="mb-1 block text-xs text-gray-500">Nama lengkap</label>
              <Input value={form.full_name} onChange={(e) => setForm((f) => ({ ...f, full_name: e.target.value }))} />
            </div>
            <div className="min-w-[200px] flex-1">
              <label className="mb-1 block text-xs text-gray-500">Email</label>
              <Input
                type="email"
                value={form.email}
                onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
              />
            </div>
            <div className="w-40">
              <label className="mb-1 block text-xs text-gray-500">Password awal</label>
              <Input
                type="password"
                value={form.password}
                onChange={(e) => setForm((f) => ({ ...f, password: e.target.value }))}
              />
            </div>
            <div className="w-44">
              <label className="mb-1 block text-xs text-gray-500">Role</label>
              <Select
                value={form.role}
                onChange={(e) => setForm((f) => ({ ...f, role: e.target.value as UserRole, plant_id: "" }))}
              >
                <option value="technician">Teknisi</option>
                <option value="supervisor">Supervisor</option>
                <option value="planner_manager">Planner / Manager</option>
                <option value="superadmin">Super Admin</option>
              </Select>
            </div>
            {form.role !== "superadmin" && (
              <div className="w-48">
                <label className="mb-1 block text-xs text-gray-500">
                  Plant {needsPlant && <span className="text-red-500">*</span>}
                  {form.role === "planner_manager" && !needsPlant && " (kosongkan = corporate)"}
                </label>
                <Select value={form.plant_id} onChange={(e) => setForm((f) => ({ ...f, plant_id: e.target.value }))}>
                  <option value="">{needsPlant ? "Pilih plant…" : "Corporate (semua plant)"}</option>
                  {plants?.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </Select>
              </div>
            )}
            <Button
              onClick={() => create.mutate()}
              disabled={
                !form.email || !form.password || !form.full_name || (needsPlant && !form.plant_id) || create.isPending
              }
            >
              {create.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
              Buat User
            </Button>
          </div>
          {create.isError && <p className="mt-2 text-xs text-red-600">Gagal membuat user. Cek email/plant sudah sesuai role.</p>}
        </CardContent>
      </Card>

      {isLoading ? (
        <div className="text-sm text-gray-500">Memuat daftar user…</div>
      ) : (
        <div className="space-y-2">
          {users?.map((u) => (
            <Card key={u.id}>
              <CardContent className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="text-sm font-medium text-gray-900">{u.full_name}</div>
                  <div className="text-xs text-gray-500">{u.email}</div>
                  <div className="mt-1 flex items-center gap-2">
                    <Badge variant="default">{ROLE_LABEL[u.role]}</Badge>
                    <span className="text-xs text-gray-400">
                      {u.plant_id ? plantMap.get(u.plant_id) ?? u.plant_id : "Corporate"}
                    </span>
                  </div>
                </div>

                {resetTarget === u.id ? (
                  <div className="flex items-center gap-2">
                    <Input
                      type="password"
                      placeholder="Password baru"
                      value={resetPassword}
                      onChange={(e) => setResetPassword(e.target.value)}
                      className="w-40"
                    />
                    <Button size="sm" onClick={() => doResetPassword.mutate()} disabled={!resetPassword || doResetPassword.isPending}>
                      Simpan
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => setResetTarget(null)}>
                      Batal
                    </Button>
                  </div>
                ) : (
                  <div className="flex items-center gap-2">
                    <Badge variant={u.is_active ? "normal" : "super_critical"}>{u.is_active ? "Aktif" : "Nonaktif"}</Badge>
                    <Button size="sm" variant="outline" onClick={() => setResetTarget(u.id)}>
                      <KeyRound className="h-3.5 w-3.5" /> Reset Password
                    </Button>
                    <Button
                      size="sm"
                      variant={u.is_active ? "danger" : "outline"}
                      onClick={() => toggleActive.mutate({ id: u.id, activate: !u.is_active })}
                      disabled={toggleActive.isPending}
                    >
                      {u.is_active ? <UserX className="h-3.5 w-3.5" /> : <UserCheck className="h-3.5 w-3.5" />}
                      {u.is_active ? "Nonaktifkan" : "Aktifkan"}
                    </Button>
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </PageShell>
  );
}

export default function AdminUsersPage() {
  return (
    <RequireRole roles={["superadmin"]}>
      <AdminUsersContent />
    </RequireRole>
  );
}