import { useState } from "react";
import { api, BLOOD_GROUPS, buildQuery, formatDate } from "../../api";
import StockGrid from "../../components/StockGrid";
import { Alert, Field, Pager, Spinner } from "../../components/ui";
import { useApi, useForm } from "../../hooks";

const REASONS = { manual: "Manual adjustment", donation: "Donation", request: "Request approved" };

export default function ManageStock() {
  const stock = useApi("/stock/");
  const [historyFilters, setHistoryFilters] = useState({ blood_group: "", reason: "", page: 1 });
  const history = useApi(
    `/stock-history/${buildQuery({
      stock__blood_group: historyFilters.blood_group,
      reason: historyFilters.reason,
      page: historyFilters.page,
    })}`
  );
  const [done, setDone] = useState("");

  const { values, setValues, errors, message, submitting, onChange, submit } = useForm({
    blood_group: "", direction: "add", amount: "", note: "",
  });

  const onSubmit = submit(async (form) => {
    setDone("");
    const row = stock.data?.find((s) => s.blood_group === form.blood_group);
    if (!row) throw Object.assign(new Error("Choose a blood group."), { errors: { blood_group: ["Choose a blood group."] } });
    const amount = parseInt(form.amount, 10);
    if (!amount || amount < 1) throw Object.assign(new Error("Enter how many units."), { errors: { amount: ["Enter a whole number of units."] } });

    const updated = await api(`/stock/${row.id}/adjust/`, {
      method: "POST",
      body: { change: form.direction === "add" ? amount : -amount, note: form.note },
    });
    setDone(`${updated.blood_group} now has ${updated.units} unit(s).`);
    setValues((v) => ({ ...v, amount: "", note: "" }));
    stock.reload();
    history.reload();
  });

  const filterHistory = (changes) => setHistoryFilters((f) => ({ ...f, ...changes, page: changes.page ?? 1 }));

  return (
    <>
      <section className="card">
        <h1>Blood stock</h1>
        <Alert>{stock.error?.message}</Alert>
        {stock.loading && !stock.data && <Spinner />}
        {stock.data && <StockGrid stock={stock.data} />}
      </section>

      <section className="card">
        <h2>Adjust stock</h2>
        <p className="muted small">
          For corrections, expired units or transfers. Donations and approved requests update stock automatically.
          Every change is recorded below with your name and reason.
        </p>
        <Alert>{message}</Alert>
        <Alert kind="success">{done}</Alert>
        <form onSubmit={onSubmit} noValidate className="adjust-form">
          <Field label="Blood group" name="blood_group" errors={errors}>
            <select name="blood_group" value={values.blood_group} onChange={onChange}>
              <option value="">Select…</option>
              {BLOOD_GROUPS.map((g) => <option key={g}>{g}</option>)}
            </select>
          </Field>
          <Field label="Add or remove" name="direction" errors={errors}>
            <div className="segmented">
              <label><input type="radio" name="direction" value="add" checked={values.direction === "add"} onChange={onChange} />Add</label>
              <label><input type="radio" name="direction" value="remove" checked={values.direction === "remove"} onChange={onChange} />Remove</label>
            </div>
          </Field>
          <Field label="Units" name="amount" errors={errors}>
            <input name="amount" type="number" min="1" value={values.amount} onChange={onChange} />
          </Field>
          <Field label="Reason" name="note" errors={errors} hint="e.g. 2 units expired, transfer from city hospital">
            <input name="note" value={values.note} onChange={onChange} maxLength={200} />
          </Field>
          <div className="field">
            <span className="field-label">&nbsp;</span>
            <button className="btn btn-primary" disabled={submitting}>{submitting ? "Saving…" : "Save change"}</button>
          </div>
        </form>
      </section>

      <section className="card">
        <h2>Stock history</h2>
        <div className="toolbar">
          <select aria-label="Blood group" value={historyFilters.blood_group} onChange={(e) => filterHistory({ blood_group: e.target.value })}>
            <option value="">All groups</option>
            {BLOOD_GROUPS.map((g) => <option key={g}>{g}</option>)}
          </select>
          <select aria-label="Reason" value={historyFilters.reason} onChange={(e) => filterHistory({ reason: e.target.value })}>
            <option value="">All reasons</option>
            {Object.entries(REASONS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </div>
        <Alert>{history.error?.message}</Alert>
        {history.loading && !history.data && <Spinner />}
        {history.data?.results.length === 0 && <p className="muted">No stock changes yet.</p>}
        {history.data?.results.length > 0 && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>When</th><th>Group</th><th>Change</th><th>Stock after</th><th>Reason</th><th>By</th></tr>
              </thead>
              <tbody>
                {history.data.results.map((h) => (
                  <tr key={h.id}>
                    <td className="nowrap small">{formatDate(h.created_at, true)}</td>
                    <td><strong>{h.blood_group}</strong></td>
                    <td className={h.change > 0 ? "change-pos" : "change-neg"}>{h.change > 0 ? `+${h.change}` : h.change}</td>
                    <td>{h.units_after}</td>
                    <td>
                      {h.reason_display}
                      {h.donor_name && <div className="small muted">Donor: {h.donor_name}</div>}
                      {h.request_patient && <div className="small muted">Patient: {h.request_patient}</div>}
                      {h.note && <div className="small muted">“{h.note}”</div>}
                    </td>
                    <td className="small">{h.changed_by || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {history.data && (
          <Pager page={historyFilters.page} count={history.data.count} onChange={(p) => filterHistory({ page: p })} />
        )}
      </section>
    </>
  );
}
