import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, buildQuery, formatDate } from "../../api";
import { Alert, EligibilityBadge, Pager, Spinner, StatusBadge } from "../../components/ui";
import { useApi } from "../../hooks";

export default function ManageRequests() {
  const [params, setParams] = useSearchParams();
  const status = params.get("status") ?? "pending";
  const emergency = params.get("emergency") === "true";
  const search = params.get("search") ?? "";
  const page = Number(params.get("page") || 1);

  const [searchInput, setSearchInput] = useState(search);
  const [reviewing, setReviewing] = useState(null); // { id, action }
  const [donorsFor, setDonorsFor] = useState(null); // request id whose matching donors are shown
  const [note, setNote] = useState("");
  const [feedback, setFeedback] = useState({ kind: "", text: "" });
  const [busy, setBusy] = useState(false);

  const list = useApi(`/requests/${buildQuery({ status, emergency: emergency && "true", search, page })}`);

  const update = (changes) => {
    const next = { status, emergency: emergency && "true", search, page: 1, ...changes };
    setParams(Object.fromEntries(Object.entries(next).filter(([, v]) => v !== "" && v !== false && v !== undefined)));
  };

  const confirmReview = async () => {
    setBusy(true);
    setFeedback({ kind: "", text: "" });
    try {
      const r = await api(`/requests/${reviewing.id}/${reviewing.action}/`, { method: "POST", body: { note } });
      setFeedback({ kind: "success", text: `Request for ${r.first_name} ${r.last_name} ${r.status}. The requester has been emailed.` });
      setReviewing(null);
      setNote("");
      list.reload();
    } catch (err) {
      setFeedback({ kind: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="card">
      <h1>Blood requests</h1>
      <form
        className="toolbar"
        onSubmit={(e) => {
          e.preventDefault();
          update({ search: searchInput.trim() });
        }}
      >
        <select value={status} onChange={(e) => update({ status: e.target.value })} aria-label="Status">
          <option value="pending">Pending</option>
          <option value="approved">Approved</option>
          <option value="declined">Declined</option>
          <option value="">All</option>
        </select>
        <label className="checkbox">
          <input type="checkbox" checked={emergency} onChange={(e) => update({ emergency: e.target.checked && "true" })} />
          Emergencies only
        </label>
        <input
          type="search"
          placeholder="Search name, phone or hospital"
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
        />
        <button className="btn btn-ghost">Search</button>
      </form>

      <Alert kind={feedback.kind}>{feedback.text}</Alert>
      <Alert>{list.error?.message}</Alert>
      {list.loading && <Spinner />}
      {list.data?.results.length === 0 && <p className="muted">No requests match these filters.</p>}

      {list.data?.results.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Patient</th><th>Group</th><th>Units</th><th>Hospital</th><th>Needed by</th><th>Contact</th><th>Status</th><th />
              </tr>
            </thead>
            <tbody>
              {list.data.results.map((r) => (
                <RequestRow
                  key={r.id}
                  r={r}
                  reviewing={reviewing?.id === r.id ? reviewing.action : null}
                  onReview={(action) => { setReviewing({ id: r.id, action }); setNote(""); }}
                  onCancel={() => setReviewing(null)}
                  note={note}
                  setNote={setNote}
                  onConfirm={confirmReview}
                  busy={busy}
                  showDonors={donorsFor === r.id}
                  onToggleDonors={() => setDonorsFor(donorsFor === r.id ? null : r.id)}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}
      {list.data && <Pager page={page} count={list.data.count} onChange={(p) => update({ page: p })} />}
    </section>
  );
}

function RequestRow({ r, reviewing, onReview, onCancel, note, setNote, onConfirm, busy, showDonors, onToggleDonors }) {
  const overdue = r.status === "pending" && new Date(r.required_by) < new Date();
  return (
    <>
      <tr className={r.emergency ? "row-emergency" : ""}>
        <td>
          <strong>{r.first_name} {r.last_name}</strong>
          {r.emergency && <span className="badge badge-emergency">emergency</span>}
          <div className="small muted">{r.age} y · {r.gender} · {r.reason}</div>
          {r.document && <a className="small" href={r.document} target="_blank" rel="noreferrer">View document</a>}
        </td>
        <td>{r.blood_group}</td>
        <td>{r.units}</td>
        <td>{r.hospital}</td>
        <td className={overdue ? "text-danger" : ""}>{formatDate(r.required_by, true)}</td>
        <td><a href={`tel:${r.phone}`}>{r.phone}</a><div className="small">{r.email}</div></td>
        <td>
          <StatusBadge status={r.status} />
          {r.reviewed_by && <div className="small muted">by {r.reviewed_by}</div>}
        </td>
        <td className="nowrap">
          {r.status === "pending" && !reviewing && (
            <>
              <button className="btn btn-primary btn-sm" onClick={() => onReview("approve")}>Approve</button>{" "}
              <button className="btn btn-ghost btn-sm" onClick={() => onReview("decline")}>Decline</button>
            </>
          )}
          {r.status === "pending" && (
            <div style={{ marginTop: "0.4rem" }}>
              <button className={`btn btn-sm ${r.emergency ? "btn-outline" : "btn-ghost"}`} onClick={onToggleDonors} aria-expanded={showDonors}>
                {showDonors ? "Hide donors" : "Find donors"}
              </button>
            </div>
          )}
        </td>
      </tr>
      {showDonors && (
        <tr className="review-row">
          <td colSpan={8}>
            <MatchingDonors requestId={r.id} />
          </td>
        </tr>
      )}
      {reviewing && (
        <tr className="review-row">
          <td colSpan={8}>
            <div className="toolbar">
              <span>
                {reviewing === "approve"
                  ? `Approving takes ${r.units} unit(s) of ${r.blood_group} out of stock.`
                  : "Decline this request?"}
              </span>
              <input
                placeholder={reviewing === "approve" ? "Note for requester (optional)" : "Reason (optional)"}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                maxLength={255}
              />
              <button className="btn btn-primary btn-sm" disabled={busy} onClick={onConfirm}>
                {busy ? "Saving…" : `Confirm ${reviewing}`}
              </button>
              <button className="btn btn-ghost btn-sm" onClick={onCancel}>Cancel</button>
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

/** Donors who can give blood to this patient: exact group first, then other compatible groups. */
function MatchingDonors({ requestId }) {
  const { data, error, loading } = useApi(`/requests/${requestId}/matching-donors/`);
  if (loading) return <Spinner label="Finding donors…" />;
  if (error) return <Alert>{error.message}</Alert>;

  return (
    <div className="inline-panel">
      <h3>
        Donors for a {data.blood_group} patient: {data.eligible_count} can donate now
      </h3>
      <p className="small muted">
        Compatible groups: {data.compatible_groups.join(", ")}. Exact matches are listed first. Always cross-match
        before transfusion.
      </p>
      {data.results.length === 0 ? (
        <p className="muted">No compatible donors registered yet.</p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Name</th><th>Group</th><th>Phone</th><th>Location</th><th>Status</th></tr></thead>
            <tbody>
              {data.results.map((d) => (
                <tr key={d.id}>
                  <td>{d.first_name} {d.last_name}</td>
                  <td><strong>{d.blood_group}</strong></td>
                  <td><a href={`tel:${d.phone}`}>{d.phone}</a></td>
                  <td>{d.location}</td>
                  <td><EligibilityBadge donor={d} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
