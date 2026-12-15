import { useState } from "react";
import { api, BLOOD_GROUPS, buildQuery, formatDate } from "../../api";
import { Alert, EligibilityBadge, Pager, Spinner } from "../../components/ui";
import { useApi } from "../../hooks";

export default function ManageDonors() {
  const [filters, setFilters] = useState({ blood_group: "", eligible: "", search: "", page: 1 });
  const [searchInput, setSearchInput] = useState("");
  const [feedback, setFeedback] = useState({ kind: "", text: "" });
  const [override, setOverride] = useState(null); // { donor, note, message }
  const list = useApi(`/donors/${buildQuery(filters)}`);

  const setFilter = (changes) => setFilters((f) => ({ ...f, ...changes, page: changes.page ?? 1 }));

  const recordDonation = async (d, overrideNote) => {
    setFeedback({ kind: "", text: "" });
    try {
      const body = overrideNote ? { units: 1, override: true, note: overrideNote } : { units: 1 };
      await api(`/donors/${d.id}/record-donation/`, { method: "POST", body });
      setOverride(null);
      setFeedback({ kind: "success", text: `Recorded a donation from ${d.first_name}. 1 unit of ${d.blood_group} added to stock.` });
      list.reload();
    } catch (err) {
      if (err.code === "donor_not_eligible") {
        // Ask staff to confirm (with a reason) instead of silently refusing.
        setOverride({ donor: d, note: "", message: err.message });
      } else {
        setFeedback({ kind: "error", text: err.errors?.note?.[0] || err.message });
      }
    }
  };

  const remove = async (d) => {
    if (!window.confirm(`Delete donor ${d.first_name} ${d.last_name}? This can't be undone.`)) return;
    setFeedback({ kind: "", text: "" });
    try {
      await api(`/donors/${d.id}/`, { method: "DELETE" });
      setFeedback({ kind: "success", text: "Donor deleted." });
      list.reload();
    } catch (err) {
      setFeedback({ kind: "error", text: err.message });
    }
  };

  return (
    <section className="card">
      <h1>Donors</h1>
      <form
        className="toolbar"
        onSubmit={(e) => {
          e.preventDefault();
          setFilter({ search: searchInput.trim() });
        }}
      >
        <select aria-label="Blood group" value={filters.blood_group} onChange={(e) => setFilter({ blood_group: e.target.value })}>
          <option value="">All groups</option>
          {BLOOD_GROUPS.map((g) => <option key={g}>{g}</option>)}
        </select>
        <select aria-label="Eligibility" value={filters.eligible} onChange={(e) => setFilter({ eligible: e.target.value })}>
          <option value="">Everyone</option>
          <option value="true">Can donate now</option>
          <option value="false">Resting (donated recently)</option>
        </select>
        <input type="search" placeholder="Search name, phone, email, location" value={searchInput} onChange={(e) => setSearchInput(e.target.value)} />
        <button className="btn btn-ghost">Search</button>
      </form>

      <Alert kind={feedback.kind}>{feedback.text}</Alert>
      <Alert>{list.error?.message}</Alert>
      {list.loading && <Spinner />}
      {list.data?.results.length === 0 && <p className="muted">No donors found.</p>}
      {list.data?.results.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Name</th><th>Group</th><th>Age</th><th>Contact</th><th>Location</th><th>Donations</th><th>Last donated</th><th /></tr>
            </thead>
            <tbody>
              {list.data.results.map((d) => (
                <DonorRow
                  key={d.id}
                  d={d}
                  override={override?.donor.id === d.id ? override : null}
                  setOverrideNote={(note) => setOverride((o) => ({ ...o, note }))}
                  cancelOverride={() => setOverride(null)}
                  onRecord={recordDonation}
                  onDelete={remove}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}
      {list.data && <Pager page={filters.page} count={list.data.count} onChange={(p) => setFilter({ page: p })} />}
    </section>
  );
}

function DonorRow({ d, override, setOverrideNote, cancelOverride, onRecord, onDelete }) {
  return (
    <>
      <tr>
        <td>
          <strong>{d.first_name} {d.last_name}</strong>
          {d.health_notes && <div className="small muted">Health: {d.health_notes}</div>}
        </td>
        <td>{d.blood_group}</td>
        <td>{d.age}</td>
        <td><a href={`tel:${d.phone}`}>{d.phone}</a><div className="small">{d.email}</div></td>
        <td>{d.location}</td>
        <td>{d.times_donated}</td>
        <td>
          {formatDate(d.last_donation_date)}
          <div><EligibilityBadge donor={d} /></div>
        </td>
        <td className="nowrap">
          <button className={`btn btn-sm ${d.is_eligible ? "btn-primary" : "btn-ghost"}`} onClick={() => onRecord(d)}>
            Record donation
          </button>{" "}
          <button className="btn btn-ghost btn-sm" onClick={() => onDelete(d)}>Delete</button>
        </td>
      </tr>
      {override && (
        <tr className="review-row">
          <td colSpan={8}>
            <Alert>{override.message}</Alert>
            <form
              className="toolbar"
              onSubmit={(e) => {
                e.preventDefault();
                onRecord(d, override.note.trim());
              }}
            >
              <input
                placeholder="Reason for recording anyway (required)"
                value={override.note}
                onChange={(e) => setOverrideNote(e.target.value)}
                maxLength={150}
              />
              <button className="btn btn-primary btn-sm" disabled={!override.note.trim()}>Record anyway</button>
              <button type="button" className="btn btn-ghost btn-sm" onClick={cancelOverride}>Cancel</button>
            </form>
          </td>
        </tr>
      )}
    </>
  );
}
