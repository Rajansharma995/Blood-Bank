import { BLOOD_GROUPS } from "../api";
import { Field } from "./ui";

/** Name / gender / age / contact / blood-group fields shared by the donor and request forms. */
export default function PersonFields({ values, errors, onChange, minAge = 0, maxAge = 120 }) {
  return (
    <>
      <div className="grid-3">
        <Field label="First name" name="first_name" errors={errors}>
          <input name="first_name" value={values.first_name} onChange={onChange} required />
        </Field>
        <Field label="Middle name (optional)" name="middle_name" errors={errors}>
          <input name="middle_name" value={values.middle_name} onChange={onChange} />
        </Field>
        <Field label="Last name" name="last_name" errors={errors}>
          <input name="last_name" value={values.last_name} onChange={onChange} required />
        </Field>
      </div>
      <div className="grid-3">
        <Field label="Gender" name="gender" errors={errors}>
          <select name="gender" value={values.gender} onChange={onChange} required>
            <option value="">Select…</option>
            <option value="M">Male</option>
            <option value="F">Female</option>
            <option value="O">Other</option>
          </select>
        </Field>
        <Field label="Age" name="age" errors={errors}>
          <input name="age" type="number" min={minAge} max={maxAge} value={values.age} onChange={onChange} required />
        </Field>
        <Field label="Blood group" name="blood_group" errors={errors}>
          <select name="blood_group" value={values.blood_group} onChange={onChange} required>
            <option value="">Select…</option>
            {BLOOD_GROUPS.map((g) => (
              <option key={g} value={g}>{g}</option>
            ))}
          </select>
        </Field>
      </div>
      <div className="grid-2">
        <Field label="Phone" name="phone" errors={errors} hint="Digits only, e.g. 9812345678">
          <input name="phone" type="tel" inputMode="tel" value={values.phone} onChange={onChange} required />
        </Field>
        <Field label="Email" name="email" errors={errors}>
          <input name="email" type="email" value={values.email} onChange={onChange} required />
        </Field>
      </div>
    </>
  );
}
