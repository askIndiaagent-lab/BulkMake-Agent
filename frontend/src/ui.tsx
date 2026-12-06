import { useEffect, useState } from "react";
import { api, Job, Qc, label } from "./api";

export function StatusPill({ status }: { status: string }) {
  const tone =
    status === "published" ? "on"
    : status === "approved" ? "on"
    : status === "in_review" || status === "scheduled" ? "wait"
    : status === "changes_requested" || status === "failed" ? "off"
    : "";
  return <span className={`pill ${tone}`}>{label(status)}</span>;
}

export function QcPanel({ qc, onReview, reviewBusy }: {
  qc: Qc | null;
  onReview?: () => void;
  reviewBusy?: boolean;
}) {
  if (!qc) {
    return (
      <div>
        <p className="muted" style={{ margin: 0 }}>Not reviewed yet.</p>
        {onReview && <button className="btn ghost" style={{ marginTop: 8 }} disabled={reviewBusy} onClick={onReview}>
          {reviewBusy ? "Running checks…" : "Run quality checks"}
        </button>}
      </div>
    );
  }
  return (
    <div>
      <div className="row" style={{ marginBottom: 8 }}>
        <span className={`pill ${qc.passed ? "on" : "off"}`}>
          {qc.passed ? "QC passed" : `${qc.blocking} blocking`}
        </span>
        {qc.warnings > 0 && <span className="pill">{qc.warnings} warning{qc.warnings === 1 ? "" : "s"}</span>}
        <span className="muted">{qc.summary}</span>
      </div>
      <ul className="checks">
        {qc.checks.map((c) => (
          <li key={c.id} className={c.status}>
            <span className="dot" aria-hidden />
            <span><strong>{c.label}</strong> — {c.detail}</span>
          </li>
        ))}
      </ul>
      {onReview && <button className="btn ghost" style={{ marginTop: 10 }} disabled={reviewBusy} onClick={onReview}>
        {reviewBusy ? "Running checks…" : "Re-run quality checks"}
      </button>}
    </div>
  );
}

/** Polls a render/research job until it settles. */
export function useJob(jobId: number | null) {
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (jobId === null) {
      setJob(null);
      return;
    }
    let live = true;
    let timer: number | undefined;
    const tick = async () => {
      try {
        const next = await api.job(jobId);
        if (!live) return;
        setJob(next);
        if (next.status === "queued" || next.status === "running") {
          timer = window.setTimeout(tick, 900);
        }
      } catch (e) {
        if (live) setError((e as Error).message);
      }
    };
    void tick();
    return () => { live = false; if (timer) window.clearTimeout(timer); };
  }, [jobId]);

  return { job, error };
}

export function JobLine({ job }: { job: Job | null }) {
  if (!job) return null;
  const tone = job.status === "failed" ? "error" : job.status === "succeeded" ? "ok" : "warn";
  return (
    <div className={`notice ${tone}`} style={{ marginTop: 10 }}>
      <strong>{label(job.kind)}:</strong> {job.message || label(job.status)}
      {(job.status === "queued" || job.status === "running") && (
        <span className="muted"> — {job.progress}%</span>
      )}
      {(job.status === "queued" || job.status === "running") && (
        <div className="bar" aria-hidden><span style={{ width: `${Math.max(2, job.progress)}%` }} /></div>
      )}
    </div>
  );
}
