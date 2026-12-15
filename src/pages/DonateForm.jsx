import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth/AuthContext";
import PersonFields from "../components/PersonFields";
import { Alert, Field } from "../components/ui";
import { useForm } from "../hooks";

const today = () => new Date().toISOString().slice(0, 10);

export default function DonateForm() {
  const { user } = useAuth();
  const [saved, setSaved] = useState(null);
  const { values, setValues, errors, message, submitting, onChange, submit } = useForm({
    first_name: "", middle_name: "", last_name: "", gender: "", age: "",
    phone: "", email: user?.email || "", blood_group: "",
    location: "", health_notes: "", last_donation_date: "",
  });

  const onSubmit = submit(async (form) => {
    const body = { ...form, last_donation_date: form.last_donation_date || null };
    const donor = await api("/donors/", { method: "POST", body });
    setSaved(donor);
  });

  if (saved) {
    return (
      <div className="card narrow center">
        <h1>Thank you, {saved.first_name}!</h1>
        <p>You're registered as a {saved.blood_group} donor. Our staff will contact you on {saved.phone} to book a donation.</p>
        <div className="actions">
          <Link to="/account" className="btn btn-primary">Go to my account</Link>
          <button className="btn btn-ghost" onClick={() => { setSaved(null); setValues((v) => ({ ...v, first_name: "", middle_name: "", last_name: "" })); }}>
            Register someone else
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="card">
      <h1>Register as a donor</h1>
      <p className="muted">Donors must be 18–65. Staff will confirm you're eligible before you donate.</p>
      <Alert>{message}</Alert>
      <form onSubmit={onSubmit} noValidate>
        <PersonFields values={values} errors={errors} onChange={onChange} minAge={18} maxAge={65} />
        <div className="grid-2">
          <Field label="Location / address" name="location" errors={errors}>
            <input name="location" value={values.location} onChange={onChange} required />
          </Field>
          <Field label="Last donation date (if any)" name="last_donation_date" errors={errors}>
            <input name="last_donation_date" type="date" max={today()} value={values.last_donation_date} onChange={onChange} />
          </Field>
        </div>
        <Field label="Known diseases or medication (optional)" name="health_notes" errors={errors}>
          <input name="health_notes" value={values.health_notes} onChange={onChange} placeholder="e.g. none" />
        </Field>
        <button className="btn btn-primary" disabled={submitting}>
          {submitting ? "Saving…" : "Register as donor"}
        </button>
      </form>
    </div>
  );
}
