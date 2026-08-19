"use client";

import { useEffect, useMemo, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { tasksApi } from "@/lib/endpoints/tasks";
import { assetsApi } from "@/lib/endpoints/assets";
import { uploadsApi } from "@/lib/endpoints/core";
import { evaluateNumeric, evaluateBoolean, BAND_LABEL, BAND_CLASS } from "@/lib/threshold";
import { PageShell } from "@/components/page-shell";
import { TaskResultsView } from "@/components/task-results-view";
import { Button } from "@/components/ui/button";
import { Card, CardContent, Input, Textarea, Badge } from "@/components/ui/base";
import { ArrowLeft, Camera, Loader2, Save, Send, CheckCircle2 } from "lucide-react";
import type { ChecklistAnswer, Threshold } from "@/types";

interface AnswerState {
  value_text?: string;
  value_number?: number;
  value_bool?: boolean;
  note?: string;
}

export default function TaskDetailPage() {
  const params = useParams<{ taskId: string }>();
  const taskId = params.taskId;
  const router = useRouter();
  const qc = useQueryClient();

  const { data: task, isLoading: taskLoading } = useQuery({
    queryKey: ["task", taskId],
    queryFn: () => tasksApi.get(taskId).then((r) => r.data),
  });

  const { data: bundle } = useQuery({
    queryKey: ["tasks-bundle"],
    queryFn: () => tasksApi.bundle().then((r) => r.data),
  });

  const bundleEntry = useMemo(
    () => bundle?.tasks.find((t) => t.task.id === taskId),
    [bundle, taskId]
  );

  const { data: asset } = useQuery({
    enabled: !!task,
    queryKey: ["asset", task?.asset_node_id],
    queryFn: () => assetsApi.get(task!.asset_node_id).then((r) => r.data),
  });

  const [answers, setAnswers] = useState<Record<string, AnswerState>>({});
  const [generalCondition, setGeneralCondition] = useState("");
  const [findingsNote, setFindingsNote] = useState("");
  const [temporaryAction, setTemporaryAction] = useState("");
  const [uploadingItemId, setUploadingItemId] = useState<string | null>(null);

  // Muat draft tersimpan (kalau ada) begitu task pertama kali termuat.
  useEffect(() => {
    if (task?.draft_state) {
      const draft = task.draft_state as {
        answers?: Record<string, AnswerState>;
        general_condition?: string;
        findings_note?: string;
        temporary_action?: string;
      };
      if (draft.answers) setAnswers(draft.answers);
      if (draft.general_condition) setGeneralCondition(draft.general_condition);
      if (draft.findings_note) setFindingsNote(draft.findings_note);
      if (draft.temporary_action) setTemporaryAction(draft.temporary_action);
    }
  }, [task?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const startMutation = useMutation({
    mutationFn: () => tasksApi.start(taskId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["task", taskId] }),
  });

  const draftMutation = useMutation({
    mutationFn: () =>
      tasksApi.saveDraft(taskId, {
        answers,
        general_condition: generalCondition,
        findings_note: findingsNote,
        temporary_action: temporaryAction,
      }),
  });

  const submitMutation = useMutation({
    mutationFn: () => {
      const payloadAnswers: ChecklistAnswer[] = Object.entries(answers).map(([item_id, a]) => ({
        item_id,
        value_text: a.value_text ?? null,
        value_number: a.value_number ?? null,
        value_bool: a.value_bool ?? null,
        note: a.note ?? null,
      }));
      const idempotencyKey =
        typeof crypto !== "undefined" && "randomUUID" in crypto
          ? crypto.randomUUID()
          : `${taskId}-${Date.now()}`;
      return tasksApi.submit(
        taskId,
        {
          answers: payloadAnswers,
          general_condition: generalCondition,
          findings_note: findingsNote || undefined,
          temporary_action: temporaryAction || undefined,
        },
        idempotencyKey
      );
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["task", taskId] });
      qc.invalidateQueries({ queryKey: ["tasks"] });
    },
  });

  function updateAnswer(itemId: string, patch: Partial<AnswerState>) {
    setAnswers((prev) => ({ ...prev, [itemId]: { ...prev[itemId], ...patch } }));
  }

  async function handlePhotoChange(itemId: string, file: File | null) {
    if (!file) return;
    setUploadingItemId(itemId);
    try {
      const presign = await uploadsApi.presign(file.name, file.type || "image/jpeg");
      await fetch(presign.data.upload_url, {
        method: "PUT",
        headers: { "Content-Type": file.type || "image/jpeg" },
        body: file,
      });
      // CATATAN INTEGRASI: backend belum punya endpoint untuk mencatat metadata foto
      // (inspection_photos) per task/item -- baru presigned URL untuk upload objek ke S3/MinIO.
      // Sebagai jembatan sementara, referensi object_key disimpan di field note jawaban ini
      // supaya tetap tertelusur; TODO backend: tambah endpoint POST /tasks/{id}/photos.
      updateAnswer(itemId, { note: `[foto: ${presign.data.object_key}] ${answers[itemId]?.note ?? ""}`.trim() });
    } catch {
      alert("Gagal mengunggah foto. Coba lagi saat koneksi stabil.");
    } finally {
      setUploadingItemId(null);
    }
  }

  if (taskLoading || !task) {
    return (
      <PageShell title="Task Inspeksi">
        <div className="flex items-center gap-2 text-sm text-gray-500">
          <Loader2 className="h-4 w-4 animate-spin" /> Memuat task…
        </div>
      </PageShell>
    );
  }

  const items = bundleEntry?.checklist_items ?? [];
  const thresholdsByItem = new Map<string, Threshold[]>();
  bundleEntry?.thresholds.forEach((t) => {
    const list = thresholdsByItem.get(t.item_id) ?? [];
    list.push(t);
    thresholdsByItem.set(t.item_id, list);
  });

  const editable = task.status === "pending" || task.status === "in_progress" || task.status === "rejected";
  const isDone = ["submitted", "supervisor_approved", "planner_approved"].includes(task.status);

  return (
    <PageShell title="Detail Task Inspeksi">
      <button
        onClick={() => router.push("/inspection")}
        className="mb-4 flex items-center gap-1 text-sm text-gray-500 hover:text-gray-700"
      >
        <ArrowLeft className="h-4 w-4" /> Kembali ke daftar task
      </button>

      <Card className="mb-6">
        <CardContent>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-xs text-gray-500">{asset?.path.replaceAll(".", " / ")}</div>
              <div className="text-lg font-semibold text-gray-900">{asset?.name ?? "Memuat aset…"}</div>
              <div className="mt-1 text-xs text-gray-500">
                Jatuh tempo {task.due_date} {task.shift && `· Shift ${task.shift}`}
              </div>
            </div>
            <Badge variant={task.status}>{task.status}</Badge>
          </div>

          {task.status === "rejected" && (
            <div className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">
              <div className="font-medium">Ditolak, perlu revisi:</div>
              <div>{task.planner_note || task.supervisor_note || "Tidak ada catatan."}</div>
              <div className="mt-1 text-xs text-red-500">
                Perbaiki jawaban di bawah lalu submit ulang. Laporan akan direview ulang dari awal (Supervisor → Planner/Manager).
              </div>
            </div>
          )}

          {task.status === "pending" && (
            <Button className="mt-4" onClick={() => startMutation.mutate()} disabled={startMutation.isPending}>
              {startMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
              Mulai Inspeksi
            </Button>
          )}
        </CardContent>
      </Card>

      {task.status !== "pending" && (
        <div className="space-y-4">
          {items.length === 0 && (
            <div className="rounded-lg border border-dashed border-gray-300 p-6 text-center text-sm text-gray-500">
              Item checklist tidak tersedia (task ini di luar bundel hari ini untuk akun Anda).
            </div>
          )}

          {items
            .sort((a, b) => a.seq - b.seq)
            .map((item) => {
              const thresholds = thresholdsByItem.get(item.id) ?? [];
              const answer = answers[item.id] ?? {};
              let band: "normal" | "critical" | "super_critical" | null = null;
              if (item.input_type === "numeric" && answer.value_number != null) {
                band = evaluateNumeric(answer.value_number, thresholds);
              } else if (item.input_type === "boolean" && answer.value_bool != null) {
                band = evaluateBoolean(answer.value_bool, thresholds);
              }

              return (
                <Card key={item.id}>
                  <CardContent>
                    <div className="mb-2 flex items-center justify-between">
                      <label className="text-sm font-medium text-gray-900">
                        {item.label}
                        {item.is_required && <span className="text-red-500"> *</span>}
                      </label>
                      {band && (
                        <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${BAND_CLASS[band]}`}>
                          {BAND_LABEL[band]}
                        </span>
                      )}
                    </div>

                    {item.input_type === "boolean" && (
                      <div className="flex gap-2">
                        <Button
                          type="button"
                          size="sm"
                          variant={answer.value_bool === true ? "primary" : "outline"}
                          disabled={!editable}
                          onClick={() => updateAnswer(item.id, { value_bool: true })}
                        >
                          Ya
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant={answer.value_bool === false ? "primary" : "outline"}
                          disabled={!editable}
                          onClick={() => updateAnswer(item.id, { value_bool: false })}
                        >
                          Tidak
                        </Button>
                      </div>
                    )}

                    {item.input_type === "numeric" && (
                      <div className="flex items-center gap-2">
                        <Input
                          type="number"
                          step="any"
                          disabled={!editable}
                          value={answer.value_number ?? ""}
                          onChange={(e) =>
                            updateAnswer(item.id, {
                              value_number: e.target.value === "" ? undefined : Number(e.target.value),
                            })
                          }
                          className="max-w-xs"
                        />
                        {item.unit && <span className="text-sm text-gray-500">{item.unit}</span>}
                      </div>
                    )}

                    {item.input_type === "dropdown" && (
                      <select
                        disabled={!editable}
                        value={answer.value_text ?? ""}
                        onChange={(e) => updateAnswer(item.id, { value_text: e.target.value })}
                        className="w-full max-w-xs rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm"
                      >
                        <option value="">Pilih…</option>
                        {item.options?.choices?.map((choice) => (
                          <option key={choice} value={choice}>
                            {choice}
                          </option>
                        ))}
                      </select>
                    )}

                    {item.input_type === "text" && (
                      <Textarea
                        disabled={!editable}
                        rows={2}
                        value={answer.value_text ?? ""}
                        onChange={(e) => updateAnswer(item.id, { value_text: e.target.value })}
                      />
                    )}

                    {item.input_type === "photo" && (
                      <div className="flex items-center gap-3">
                        <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-600 hover:bg-gray-50">
                          <Camera className="h-4 w-4" />
                          {uploadingItemId === item.id ? "Mengunggah…" : "Ambil / Pilih Foto"}
                          <input
                            type="file"
                            accept="image/*"
                            capture="environment"
                            className="hidden"
                            disabled={!editable}
                            onChange={(e) => handlePhotoChange(item.id, e.target.files?.[0] ?? null)}
                          />
                        </label>
                        {answer.note?.startsWith("[foto:") && (
                          <span className="flex items-center gap-1 text-xs text-green-600">
                            <CheckCircle2 className="h-3.5 w-3.5" /> Terunggah
                          </span>
                        )}
                      </div>
                    )}
                  </CardContent>
                </Card>
              );
            })}

          <Card>
            <CardContent className="space-y-3">
              <div>
                <label className="mb-1 block text-sm font-medium text-gray-900">
                  Kondisi Umum <span className="text-red-500">*</span>
                </label>
                <Textarea
                  disabled={!editable}
                  rows={2}
                  value={generalCondition}
                  onChange={(e) => setGeneralCondition(e.target.value)}
                  placeholder="Deskripsikan kondisi umum aset"
                />
              </div>
              <div>
                <label className="mb-1 block text-sm font-medium text-gray-900">Temuan</label>
                <Textarea
                  disabled={!editable}
                  rows={2}
                  value={findingsNote}
                  onChange={(e) => setFindingsNote(e.target.value)}
                />
              </div>
              <div>
                <label className="mb-1 block text-sm font-medium text-gray-900">Tindakan Sementara</label>
                <Textarea
                  disabled={!editable}
                  rows={2}
                  value={temporaryAction}
                  onChange={(e) => setTemporaryAction(e.target.value)}
                />
              </div>
            </CardContent>
          </Card>

          {editable && (
            <div className="flex flex-wrap items-center gap-3 pb-6">
              <Button variant="outline" onClick={() => draftMutation.mutate()} disabled={draftMutation.isPending}>
                {draftMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
                Simpan Draft
              </Button>
              <Button
                onClick={() => submitMutation.mutate()}
                disabled={submitMutation.isPending || !generalCondition.trim()}
              >
                {submitMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                Submit
              </Button>
              {draftMutation.isSuccess && <span className="text-xs text-green-600">Draft tersimpan.</span>}
              {submitMutation.isError && (
                <span className="text-xs text-red-600">Gagal submit. Task mungkin sudah berubah status.</span>
              )}
            </div>
          )}

          {isDone && (
            <div className="space-y-3">
              <div className="rounded-lg bg-green-50 p-3 text-sm text-green-700">
                Laporan sudah disubmit ({task.status}). Input terkunci — perubahan hanya lewat proses revisi jika ditolak.
              </div>
              <Card>
                <CardContent>
                  <TaskResultsView taskId={task.id} />
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      )}
    </PageShell>
  );
}