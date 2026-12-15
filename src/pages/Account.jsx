import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { api, formatDate } from "../api";
import { useAuth } from "../auth/AuthContext";
import { Alert, EligibilityBadge, Field, Spinner, StatusBadge } from "../components/ui";
import { useApi, useForm } from "../hooks";

export default function Account() {
  const { user } = useAuth();
  const location = useLocation();
  const requests = useApi("/requests/?page_size=50");
  const donors = useApi("/donors/?page_size=50");
  const [actionError, setActionError] = useState("");

  const cancel = async (id) => {
    if (!window.confirm("Cancel this request?")) return;
    setActionError("");
    try {
      await api(`/requests/${id}/`, { method: "DELETE" });
      requests.reload();
    } catch (err) {
      setActionError(err.message);
    }
  };

  return (
    <>
      <section className="card">
        {location.state?.welcome && <Alert kind="success">Your email is confirmed. Welcome aboard!</Alert>}
        <h1>Hi, {user.name}</h1>
        <p className="muted">{user.email}{user.is_admin && " · Staff"}</p>
        <div className="actions">
          <Link to="/donate" className="btn btn-primary">Register as donor</Link>
          <Link to="/request" className="btn btn-outline">Request blood</Link>
          {user.is_admin && <Link to="/staff" className="btn btn-ghost">Staff dashboard</Link>}
        </div>
      </section>

      <section className="card">
        <h2>My blood requests</h2>
        <Alert>{actionError || requests.error?.message}</Alert>
        {requests.loading && <Spinner />}
        {requests.data?.results.length === 0 && <p className="muted">You haven't requested blood yet.</p>}
        {requests.data?.results.length > 0 && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Patient</th><th>Group</th><th>Units</th><th>Hospital</th><th>Needed by</th><th>Status</th><th /></tr>
              </thead>
              <tbody>
                {requests.data.results.map((r) => (
                  <tr key={r.id}>
                    <td>{r.first_name} {r.last_name}{r.emergency && <span className="badge badge-emergency">emergency</span>}</td>
                    <td>{r.blood_group}</td>
                    <td>{r.units}</td>
                    <td>{r.hospital}</td>
                    <td>{formatDate(r.required_by, true)}</td>
                    <td>
                      <StatusBadge status={r.status} />
                      {r.staff_note && <div className="small muted">{r.staff_note}</div>}
                    </td>
                    <td>{r.status === "pending" && <button className="btn btn-ghost btn-sm" onClick={() => cancel(r.id)}>Cancel</button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="card">
        <h2>My donor registrations</h2>
        {donors.loading && <Spinner />}
        <Alert>{donors.error?.message}</Alert>
        {donors.data?.results.length === 0 && <p className="muted">You haven't registered as a donor yet.</p>}
        {donors.data?.results.length > 0 && (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Name</th><th>Group</th><th>Times donated</th><th>Last donation</th><th>Status</th></tr></thead>
              <tbody>
                {donors.data.results.map((d) => (
                  <tr key={d.id}>
                    <td>{d.first_name} {d.last_name}</td>
                    <td>{d.blood_group}</td>
                    <td>{d.times_donated}</td>
                    <td>{formatDate(d.last_donation_date)}</td>
                    <td><EligibilityBadge donor={d} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <ChangePassword />
    </>
  );
}

function ChangePassword() {
  const [done, setDone] = useState("");
  const { values, setValues, errors, message, submitting, onChange, submit } = useForm({
    old_password: "", password: "", password2: "",
  });

  const onSubmit = submit(async (form) => {
    const res = await api("/auth/change-password/", { method: "POST", body: form });
    setDone(res.detail);
    setValues({ old_password: "", password: "", password2: "" });
  });

  return (
    <section className="card">
      <h2>Change password</h2>
      <Alert>{message}</Alert>
      <Alert kind="success">{done}</Alert>
      <form onSubmit={onSubmit} noValidate className="grid-3">
        <Field label="Current password" name="old_password" errors={errors}>
          <input name="old_password" type="password" autoComplete="current-password" value={values.old_password} onChange={onChange} required />
        </Field>
        <Field label="New password" name="password" errors={errors}>
          <input name="password" type="password" autoComplete="new-password" value={values.password} onChange={onChange} required />
        </Field>
        <Field label="Confirm new password" name="password2" errors={errors}>
          <input name="password2" type="password" autoComplete="new-password" value={values.password2} onChange={onChange} required />
        </Field>
        <div>
          <button className="btn btn-primary" disabled={submitting}>{submitting ? "Saving…" : "Change password"}</button>
        </div>
      </form>
    </section>
  );
}
