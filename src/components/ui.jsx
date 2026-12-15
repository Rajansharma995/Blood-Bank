import { useEffect, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

export function Spinner({ label = "Loading…" }) {
  // The free hosting plan sleeps when idle; explain the wait instead of looking broken.
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setSlow(true), 4000);
    return () => clearTimeout(t);
  }, []);
  return (
    <div className="spinner" role="status">
      <span className="spinner-dot" aria-hidden="true" />
      <span>
        {label}
        {slow && <span className="spinner-slow">Waking up the server. This can take up to a minute the first time.</span>}
      </span>
    </div>
  );
}

export function Alert({ kind = "error", children }) {
  if (!children) return null;
  return (
    <div className={`alert alert-${kind}`} role={kind === "error" ? "alert" : "status"}>
      {children}
    </div>
  );
}

/** Label + input + per-field server error. Pass the input as children. */
export function Field({ label, name, errors, hint, children }) {
  const messages = errors?.[name];
  return (
    <label className={`field ${messages ? "has-error" : ""}`}>
      <span className="field-label">{label}</span>
      {children}
      {hint && !messages && <span className="field-hint">{hint}</span>}
      {messages && <span className="field-error">{[].concat(messages).join(" ")}</span>}
    </label>
  );
}

/** "Can donate" or "Rests until <date>" for a donor. */
export function EligibilityBadge({ donor }) {
  if (donor.is_eligible) return <span className="badge badge-approved badge-plain">Can donate</span>;
  const until = new Date(`${donor.next_eligible_date}T00:00:00`).toLocaleDateString(undefined, { dateStyle: "medium" });
  return <span className="badge badge-pending badge-plain" title="Minimum gap between donations">Rests until {until}</span>;
}

export function StatusBadge({ status }) {
  return <span className={`badge badge-${status}`}>{status}</span>;
}

export function Pager({ page, count, pageSize = 10, onChange }) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (pages <= 1) return null;
  return (
    <div className="pager">
      <button className="btn btn-ghost" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        ← Previous
      </button>
      <span>
        Page {page} of {pages}
      </span>
      <button className="btn btn-ghost" disabled={page >= pages} onClick={() => onChange(page + 1)}>
        Next →
      </button>
    </div>
  );
}

/** Sends logged-out users to /login (and non-staff away from staff pages). */
export function ProtectedRoute({ staff = false, children }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <Spinner />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (staff && !user.is_admin) return <Navigate to="/account" replace />;
  return children;
}
