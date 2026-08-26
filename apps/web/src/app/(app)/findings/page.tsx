"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { findingsApi } from "@/lib/endpoints/domain";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { PageShell } from "@/components/page-shell";
import { Card, CardContent, Select, Badge, Textarea } from "@/components/ui/base";
import { Button } from "@/components/ui/button";
import {
  AlertTriangle,
  ShieldAlert,
  X,
  Loader2,
  MapPin,
  ClipboardList,
  Camera,
  Lightbulb,
  MessageSquare,
  Check,
  RotateCcw,
  ChevronRight,
} from "lucide-react";
import type { FindingStatus, FindingDetail } from "@/types";

const STATUS_LABEL: Record<FindingStatus, string> = {
  open: "Baru",
  acknowledged: "Diakui",
  solution_proposed: "Menunggu Feedback",
  closed: "Selesai",
};

function DetailRow({ label, value }: { label: string; value: React.ReactNode }) {
  if (!value) return null;
  return (
    <div>
      <div className="text-xs font-medium uppercase tracking-wide text-gray-400">{label}</div>
      <div className="mt-0.5 text-sm text-gray-800">{value}</div>
    </div>
  );
}

function ResolutionTimeline({ resolutions }: { resolutions: FindingDetail["resolutions"] }) {
  if (resolutions.length === 0) {
    return <p className="text-sm text-gray-400">Belum ada usulan solusi yang diajukan.</p>;
  }
  return (
    <div className="space-y-3">
      {resolutions.map((r, idx) => (
        <div key={r.id} className="rounded-lg border border-gray-200 p-3">
          <div className="mb-1.5 flex items-center justify-between">
            <span className="text-xs font-medium text-gray-500">
              Putaran {idx + 1} · {r.proposed_by_name}
            </span>
            <Badge variant={r.decision}>
              {r.decision === "pending_feedback" ? "Menunggu Feedback" : r.decision === "approved" ? "Disetujui" : "Perlu Revisi"}
            </Badge>
          </div>
          <p className="whitespace-pre-wrap text-sm text-gray-700">{r.proposed_solution}</p>
          <p className="mt-1 text-xs text-gray-400">{new Date(r.created_at).toLocaleString("id-ID")}</p>

          {r.decision !== "pending_feedback" && (
            <div className="mt-2 flex items-start gap-2 rounded-md bg-gray-50 p-2.5">
              {r.decision === "approved" ? (
                <Check className="mt-0.5 h-4 w-4 shrink-0 text-green-600" />
              ) : (
                <RotateCcw className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
              )}
              <div>
                <p className="text-xs font-medium text-gray-600">
                  Feedback dari {r.reviewed_by_name} · {r.reviewed_at && new Date(r.reviewed_at).toLocaleString("id-ID")}
                </p>
                {r.feedback_note && <p className="mt-0.5 text-sm text-gray-700">{r.feedback_note}</p>}
              </div>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

function FindingDetailPanel({ findingId, onClose }: { findingId: string; onClose: () => void }) {
  const qc = useQueryClient();
  const { data: me } = useCurrentUser();
  const [solutionText, setSolutionText] = useState("");
  const [feedbackNote, setFeedbackNote] = useState("");

  const { data: finding, isLoading } = useQuery({
    queryKey: ["finding-detail", findingId],
    queryFn: () => findingsApi.detail(findingId).then((r) => r.data),
  });

  const acknowledge = useMutation({
    mutationFn: () => findingsApi.updateStatus(findingId, "acknowledged"),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["finding-detail", findingId] });
      qc.invalidateQueries({ queryKey: ["findings"] });
    },
  });

  const propose = useMutation({
    mutationFn: () => findingsApi.proposeResolution(findingId, solutionText),
    onSuccess: () => {
      setSolutionText("");
      qc.invalidateQueries({ queryKey: ["finding-detail", findingId] });
      qc.invalidateQueries({ queryKey: ["findings"] });
    },
  });

  const feedback = useMutation({
    mutationFn: ({ resolutionId, decision }: { resolutionId: string; decision: "approved" | "needs_revision" }) =>
      findingsApi.giveFeedback(resolutionId, decision, feedbackNote || undefined),
    onSuccess: () => {
      setFeedbackNote("");
      qc.invalidateQueries({ queryKey: ["finding-detail", findingId] });
      qc.invalidateQueries({ queryKey: ["findings"] });
      qc.invalidateQueries({ queryKey: ["findings-feedback-inbox"] });
    },
  });

  const pendingResolution = finding?.resolutions.find((r) => r.decision === "pending_feedback");
  const canPropose = me?.role === "supervisor" && (finding?.status === "open" || finding?.status === "acknowledged");
  const canGiveFeedback = me?.role === "planner_manager" && !!pendingResolution;

  return (
    <div className="fixed inset-0 z-40 flex items-stretch justify-end bg-black/30" onClick={onClose}>
      <div className="flex h-full w-full max-w-xl flex-col overflow-y-auto bg-white shadow-xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between border-b border-gray-100 px-5 py-4">
          <h2 className="text-base font-semibold text-gray-900">Detail Temuan</h2>
          <button onClick={onClose} className="rounded-lg p-1.5 text-gray-400 hover:bg-gray-100 hover:text-gray-600">
            <X className="h-5 w-5" />
          </button>
        </div>

        {isLoading || !finding ? (
          <div className="flex flex-1 items-center justify-center">
            <Loader2 className="h-6 w-6 animate-spin text-brand-500" />
          </div>
        ) : (
          <div className="flex-1 space-y-6 px-5 py-5">
            {/* 1. Ringkasan abnormality */}
            <div className="rounded-xl border border-gray-200 p-4">
              <div className="mb-3 flex items-start gap-3">
                {finding.severity === "super_critical" ? (
                  <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-red-600" />
                ) : (
                  <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
                )}
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-gray-900">{finding.description || "Temuan tanpa deskripsi"}</p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    <Badge variant={finding.severity}>{finding.severity}</Badge>
                    <Badge variant={finding.status}>{STATUS_LABEL[finding.status]}</Badge>
                  </div>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <DetailRow
                  label="Lokasi"
                  value={
                    <span className="flex items-start gap-1.5">
                      <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-gray-400" />
                      {finding.asset_path_label}
                    </span>
                  }
                />
                <DetailRow
                  label="Item Checklist"
                  value={
                    <span className="flex items-start gap-1.5">
                      <ClipboardList className="mt-0.5 h-3.5 w-3.5 shrink-0 text-gray-400" />
                      {finding.item_label}
                    </span>
                  }
                />
                {finding.result && (
                  <DetailRow
                    label="Nilai Terukur"
                    value={
                      finding.result.value_number !== null
                        ? `${finding.result.value_number}${finding.item_unit ? ` ${finding.item_unit}` : ""}`
                        : finding.result.value_bool !== null
                        ? finding.result.value_bool
                          ? "Ya"
                          : "Tidak"
                        : finding.result.value_text || "-"
                    }
                  />
                )}
                <DetailRow label="Ditemukan oleh" value={finding.task.assigned_user_name} />
                <DetailRow
                  label="Waktu Submit"
                  value={finding.task.submitted_at ? new Date(finding.task.submitted_at).toLocaleString("id-ID") : "-"}
                />
                <DetailRow label="Catatan Pengukuran" value={finding.result?.note} />
              </div>

              {(finding.task.general_condition || finding.task.findings_note || finding.task.temporary_action) && (
                <div className="mt-3 space-y-2 border-t border-gray-100 pt-3">
                  <DetailRow label="Kondisi Umum" value={finding.task.general_condition} />
                  <DetailRow label="Catatan Temuan Teknisi" value={finding.task.findings_note} />
                  <DetailRow label="Tindakan Sementara" value={finding.task.temporary_action} />
                </div>
              )}

              {finding.photo_urls.length > 0 && (
                <div className="mt-3 border-t border-gray-100 pt-3">
                  <div className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wide text-gray-400">
                    <Camera className="h-3.5 w-3.5" /> Foto ({finding.photo_urls.length})
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {finding.photo_urls.map((url, i) => (
                      <div
                        key={i}
                        className="flex h-16 w-16 items-center justify-center rounded-lg border border-gray-200 bg-gray-50 text-[10px] text-gray-400"
                        title={url}
                      >
                        Foto {i + 1}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {finding.status === "open" && (
                <div className="mt-4 border-t border-gray-100 pt-3">
                  <Button size="sm" variant="outline" onClick={() => acknowledge.mutate()} disabled={acknowledge.isPending}>
                    {acknowledge.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
                    Acknowledge
                  </Button>
                  <p className="mt-1.5 text-xs text-gray-400">
                    Tandai bahwa temuan ini sudah diketahui/ditinjau sebelum mengajukan usulan solusi.
                  </p>
                </div>
              )}
            </div>

            {/* 2 & 3. Riwayat usulan solusi & feedback */}
            <div>
              <h3 className="mb-2 flex items-center gap-1.5 text-sm font-semibold text-gray-900">
                <MessageSquare className="h-4 w-4 text-gray-400" /> Riwayat Tindak Lanjut
              </h3>
              <ResolutionTimeline resolutions={finding.resolutions} />
            </div>

            {/* Form: supervisor mengajukan solusi */}
            {canPropose && (
              <div className="rounded-xl border border-brand-200 bg-brand-50/40 p-4">
                <h4 className="mb-2 flex items-center gap-1.5 text-sm font-semibold text-gray-900">
                  <Lightbulb className="h-4 w-4 text-brand-600" /> Ajukan Usulan Solusi
                </h4>
                <Textarea
                  rows={3}
                  value={solutionText}
                  onChange={(e) => setSolutionText(e.target.value)}
                  placeholder="Jelaskan tindakan perbaikan yang diusulkan untuk temuan ini…"
                />
                <p className="mt-1.5 text-xs text-gray-500">
                  Usulan ini akan dikirim ke atasan Anda untuk ditinjau dan diberi feedback.
                </p>
                <Button
                  size="sm"
                  className="mt-2"
                  onClick={() => propose.mutate()}
                  disabled={!solutionText.trim() || propose.isPending}
                >
                  {propose.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <ChevronRight className="h-4 w-4" />}
                  Kirim Usulan ke Atasan
                </Button>
                {propose.isError && (
                  <p className="mt-2 text-xs text-red-600">
                    Gagal mengirim usulan. Pastikan akun Anda sudah memiliki atasan terdaftar (Admin &gt; Manajemen User).
                  </p>
                )}
              </div>
            )}

            {/* Form: atasan memberi feedback */}
            {canGiveFeedback && pendingResolution && (
              <div className="rounded-xl border border-purple-200 bg-purple-50/40 p-4">
                <h4 className="mb-2 flex items-center gap-1.5 text-sm font-semibold text-gray-900">
                  <MessageSquare className="h-4 w-4 text-purple-600" /> Beri Feedback atas Usulan {pendingResolution.proposed_by_name}
                </h4>
                <Textarea
                  rows={2}
                  value={feedbackNote}
                  onChange={(e) => setFeedbackNote(e.target.value)}
                  placeholder="Catatan feedback (opsional untuk setuju, disarankan untuk minta revisi)…"
                />
                <div className="mt-2 flex gap-2">
                  <Button
                    size="sm"
                    onClick={() => feedback.mutate({ resolutionId: pendingResolution.id, decision: "approved" })}
                    disabled={feedback.isPending}
                  >
                    {feedback.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
                    Setujui &amp; Tutup Temuan
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => feedback.mutate({ resolutionId: pendingResolution.id, decision: "needs_revision" })}
                    disabled={feedback.isPending}
                  >
                    <RotateCcw className="h-4 w-4" /> Minta Revisi
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export default function FindingsPage() {
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const { data: me } = useCurrentUser();

  const { data: findings, isLoading } = useQuery({
    queryKey: ["findings", severity, status],
    queryFn: () =>
      findingsApi
        .list({ ...(severity ? { severity } : {}), ...(status ? { status_: status } : {}) })
        .then((r) => r.data),
  });

  // Notifikasi ringkas untuk planner/manager: berapa usulan solusi dari bawahannya
  // yang sedang menunggu feedback (lihat GET /findings/resolutions/inbox).
  const { data: inbox } = useQuery({
    queryKey: ["findings-feedback-inbox"],
    queryFn: () => findingsApi.feedbackInbox().then((r) => r.data),
    enabled: me?.role === "planner_manager",
  });

  return (
    <PageShell title="Findings">
      {me?.role === "planner_manager" && inbox && inbox.length > 0 && (
        <div className="mb-4 flex items-center gap-2 rounded-lg border border-purple-200 bg-purple-50 px-3.5 py-2.5 text-sm text-purple-800">
          <MessageSquare className="h-4 w-4 shrink-0" />
          Ada <strong>{inbox.length}</strong> usulan solusi dari tim Anda yang menunggu feedback. Klik temuan berstatus
          "Menunggu Feedback" di bawah untuk meninjau.
        </div>
      )}

      <div className="mb-4 flex flex-wrap gap-3">
        <Select value={severity} onChange={(e) => setSeverity(e.target.value)} className="w-48">
          <option value="">Semua severity</option>
          <option value="critical">Critical</option>
          <option value="super_critical">Super Critical</option>
        </Select>
        <Select value={status} onChange={(e) => setStatus(e.target.value)} className="w-48">
          <option value="">Semua status</option>
          <option value="open">Baru</option>
          <option value="acknowledged">Diakui</option>
          <option value="solution_proposed">Menunggu Feedback</option>
          <option value="closed">Selesai</option>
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
          {findings.map((f) => (
            <Card key={f.id} className="cursor-pointer hover:border-brand-300" onClick={() => setSelectedId(f.id)}>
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
                      <Badge variant={f.status}>{STATUS_LABEL[f.status]}</Badge>
                    </div>
                  </div>
                </div>
                <ChevronRight className="h-4 w-4 shrink-0 text-gray-300" />
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {selectedId && <FindingDetailPanel findingId={selectedId} onClose={() => setSelectedId(null)} />}
    </PageShell>
  );
}
