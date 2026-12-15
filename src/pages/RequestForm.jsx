import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import PersonFields from "../components/PersonFields";
import StockGrid from "../components/StockGrid";
import { Alert, Field } from "../components/ui";
import { useApi, useForm, useSiteConfig } from "../hooks";

// <input type="datetime-local"> wants "YYYY-MM-DDTHH:mm" in local time
const localInputValue = (date) => {
  const d = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return d.toISOString().slice(0, 16);
};

export default function RequestForm() {
  const stock = useApi("/stock/", { auth: false });
  const config = useSiteConfig();
  const [saved, setSaved] = useState(null);
  const { values, errors, message, submitting, onChange, submit } = useForm({
    first_name: "", middle_name: "", last_name: "", gender: "", age: "",
    phone: "", email: "", blood_group: "", reason: "", hospital: "",
    units: 1, emergency: false, required_by: localInputValue(new Date(Date.now() + 24 * 3600 * 1000)),
    document: null,
  });

  const onSubmit = submit(async (form) => {
    const body = new FormData();
    Object.entries(form).forEach(([key, value]) => {
      if (key === "document") {
        if (value) body.append(key, value);
      } else if (key === "required_by") {
        body.append(key, value ? new Date(value).toISOString() : ""); // send timezone-aware time
      } else {
        body.append(key, value);
      }
    });
    setSaved(await api("/requests/", { method: "POST", body }));
  });

  if (saved) {
    return (
      <div className="card narrow center">
        <h1>Request received</h1>
        <p>
          Your request for {saved.units} unit(s) of {saved.blood_group} is <strong>pending review</strong>
          {saved.emergency && " and marked as an emergency"}. You'll get an email at {saved.email} when staff respond.
        </p>
        <Link to="/account" className="btn btn-primary">Track my requests</Link>
      </div>
    );
  }

  const available = stock.data?.find((s) => s.blood_group === values.blood_group);

  return (
    <div className="card">
      <h1>Request blood</h1>
      {stock.data && (
        <details className="stock-details">
          <summary>See current stock</summary>
          <StockGrid stock={stock.data} />
        </details>
      )}
      <Alert>{message}</Alert>
      <form onSubmit={onSubmit} noValidate>
        <h2 className="form-section">Patient</h2>
        <PersonFields values={values} errors={errors} onChange={onChange} />

        <h2 className="form-section">Request</h2>
        <div className="grid-3">
          <Field label="Hospital" name="hospital" errors={errors}>
            <input name="hospital" value={values.hospital} onChange={onChange} required />
          </Field>
          <Field
            label="Units needed"
            name="units"
            errors={errors}
            hint={available ? `${available.units} unit(s) of ${available.blood_group} in stock` : undefined}
          >
            <input name="units" type="number" min="1" max="20" value={values.units} onChange={onChange} required />
          </Field>
          <Field label="Needed by" name="required_by" errors={errors}>
            <input name="required_by" type="datetime-local" value={values.required_by} onChange={onChange} required />
          </Field>
        </div>
        <Field label="Reason / incident" name="reason" errors={errors}>
          <input name="reason" value={values.reason} onChange={onChange} placeholder="e.g. surgery, accident, anaemia" required />
        </Field>
        {config?.uploads_enabled && (
          <Field label="Doctor's note or requisition (optional, JPG/PNG/PDF, max 5 MB)" name="document" errors={errors}>
            <input name="document" type="file" accept=".jpg,.jpeg,.png,.pdf" onChange={onChange} />
          </Field>
        )}
        <label className="checkbox">
          <input name="emergency" type="checkbox" checked={values.emergency} onChange={onChange} />
          This is an emergency
        </label>
        <button className="btn btn-primary" disabled={submitting}>
          {submitting ? "Submitting…" : "Submit request"}
        </button>
      </form>
    </div>
  );
}
