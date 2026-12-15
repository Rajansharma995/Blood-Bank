import { useEffect, useRef, useState } from "react";
import { Link, Navigate, useLocation, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth/AuthContext";
import { Alert, Field, Spinner } from "../components/ui";
import { useForm, useSiteConfig } from "../hooks";

export function Login() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const config = useSiteConfig();
  const { values, errors, message, code, submitting, onChange, submit } = useForm({ email: "", password: "" });

  // Send people back to the page that asked them to log in.
  const destination = (u) => location.state?.from || (u.is_admin ? "/staff" : "/account");

  if (user) return <Navigate to={destination(user)} replace />;

  const onSubmit = submit(async ({ email, password }) => {
    const u = await login(email, password);
    navigate(destination(u), { replace: true });
  });

  return (
    <div className="card narrow">
      <h1>Log in</h1>
      <p className="muted">Donors, requesters and blood bank staff all log in here.</p>
      <DemoLogins />
      <Alert>{message}</Alert>
      {code === "email_not_verified" && <ResendVerification email={values.email} />}
      <form onSubmit={onSubmit} noValidate>
        <Field label="Email" name="email" errors={errors}>
          <input name="email" type="email" autoComplete="email" value={values.email} onChange={onChange} required />
        </Field>
        <Field label="Password" name="password" errors={errors}>
          <input name="password" type="password" autoComplete="current-password" value={values.password} onChange={onChange} required />
        </Field>
        <button className="btn btn-primary btn-block" disabled={submitting}>
          {submitting ? "Logging in…" : "Log in"}
        </button>
      </form>
      <p className="form-links">
        {config?.email_enabled !== false && <><Link to="/forgot-password">Forgot password?</Link> · </>}
        <Link to="/register">Create an account</Link>
      </p>
    </div>
  );
}

export function Register() {
  const { user, register } = useAuth();
  const navigate = useNavigate();
  const [registeredEmail, setRegisteredEmail] = useState("");
  const { values, errors, message, submitting, onChange, submit } = useForm({
    name: "", email: "", password: "", password2: "",
  });

  if (user) return <Navigate to="/account" replace />;

  const onSubmit = submit(async (form) => {
    const res = await register(form);
    if (res.token) navigate("/account", { replace: true }); // no email confirmation needed
    else setRegisteredEmail(res.user.email);
  });

  if (registeredEmail) {
    return (
      <div className="card narrow center">
        <h1>Check your email</h1>
        <p>
          We've sent a confirmation link to <strong>{registeredEmail}</strong>. Open it to activate your account.
          The link works for 3 days.
        </p>
        <p className="muted small">
          Running locally without email set up? The link is printed in the terminal where the Django server is running.
        </p>
        <ResendVerification email={registeredEmail} label="Didn't get it? Send again" />
      </div>
    );
  }

  return (
    <div className="card narrow">
      <h1>Create an account</h1>
      <Alert>{message}</Alert>
      <form onSubmit={onSubmit} noValidate>
        <Field label="Full name" name="name" errors={errors}>
          <input name="name" autoComplete="name" value={values.name} onChange={onChange} required />
        </Field>
        <Field label="Email" name="email" errors={errors}>
          <input name="email" type="email" autoComplete="email" value={values.email} onChange={onChange} required />
        </Field>
        <Field label="Password" name="password" errors={errors} hint="At least 8 characters, not all numbers.">
          <input name="password" type="password" autoComplete="new-password" value={values.password} onChange={onChange} required />
        </Field>
        <Field label="Confirm password" name="password2" errors={errors}>
          <input name="password2" type="password" autoComplete="new-password" value={values.password2} onChange={onChange} required />
        </Field>
        <button className="btn btn-primary btn-block" disabled={submitting}>
          {submitting ? "Creating account…" : "Register"}
        </button>
      </form>
      <p className="form-links">
        Already have an account? <Link to="/login">Log in</Link>
      </p>
    </div>
  );
}

export function ForgotPassword() {
  const [sent, setSent] = useState("");
  const { values, errors, message, submitting, onChange, submit } = useForm({ email: "" });

  const onSubmit = submit(async (form) => {
    const res = await api("/auth/password-reset/", { method: "POST", body: form, auth: false });
    setSent(res.detail);
  });

  return (
    <div className="card narrow">
      <h1>Forgot password</h1>
      <p className="muted">Enter your email and we'll send you a link to choose a new password.</p>
      <Alert>{message}</Alert>
      <Alert kind="success">{sent}</Alert>
      {!sent && (
        <form onSubmit={onSubmit} noValidate>
          <Field label="Email" name="email" errors={errors}>
            <input name="email" type="email" autoComplete="email" value={values.email} onChange={onChange} required />
          </Field>
          <button className="btn btn-primary btn-block" disabled={submitting}>
            {submitting ? "Sending…" : "Send reset link"}
          </button>
        </form>
      )}
      <p className="form-links"><Link to="/login">Back to log in</Link></p>
    </div>
  );
}

export function ResetPassword() {
  const { uid, token } = useParams();
  const [done, setDone] = useState("");
  const { values, errors, message, submitting, onChange, submit } = useForm({ password: "", password2: "" });

  const onSubmit = submit(async (form) => {
    const res = await api(`/auth/password-reset/${uid}/${token}/`, { method: "POST", body: form, auth: false });
    setDone(res.detail);
  });

  return (
    <div className="card narrow">
      <h1>Choose a new password</h1>
      <Alert>{message}</Alert>
      {done ? (
        <>
          <Alert kind="success">{done}</Alert>
          <Link to="/login" className="btn btn-primary btn-block">Log in</Link>
        </>
      ) : (
        <form onSubmit={onSubmit} noValidate>
          <Field label="New password" name="password" errors={errors}>
            <input name="password" type="password" autoComplete="new-password" value={values.password} onChange={onChange} required />
          </Field>
          <Field label="Confirm new password" name="password2" errors={errors}>
            <input name="password2" type="password" autoComplete="new-password" value={values.password2} onChange={onChange} required />
          </Field>
          <button className="btn btn-primary btn-block" disabled={submitting}>
            {submitting ? "Saving…" : "Reset password"}
          </button>
        </form>
      )}
    </div>
  );
}

export function VerifyEmail() {
  const { token } = useParams();
  const { verifyEmail } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const started = useRef(false); // React StrictMode runs effects twice in development

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    verifyEmail(token)
      .then(() => navigate("/account", { replace: true, state: { welcome: true } }))
      .catch((err) => setError(err.message));
  }, [token, verifyEmail, navigate]);

  return (
    <div className="card narrow center">
      <h1>Confirming your email</h1>
      {error ? (
        <>
          <Alert>{error}</Alert>
          <p className="muted">Enter your email to get a new link.</p>
          <ResendVerification askEmail />
        </>
      ) : (
        <Spinner label="Just a moment…" />
      )}
    </div>
  );
}

/** Button (optionally with an email box) that re-sends the confirmation link. */
function ResendVerification({ email: knownEmail = "", askEmail = false, label = "Send a new confirmation link" }) {
  const [email, setEmail] = useState(knownEmail);
  const [state, setState] = useState({ busy: false, done: "", error: "" });

  const resend = async (e) => {
    e?.preventDefault();
    setState({ busy: true, done: "", error: "" });
    try {
      const res = await api("/auth/resend-verification/", { method: "POST", body: { email }, auth: false });
      setState({ busy: false, done: res.detail, error: "" });
    } catch (err) {
      setState({ busy: false, done: "", error: err.message });
    }
  };

  if (state.done) return <Alert kind="success">{state.done}</Alert>;
  return (
    <form onSubmit={resend} className="resend">
      <Alert>{state.error}</Alert>
      {askEmail && (
        <Field label="Email" name="email">
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </Field>
      )}
      <button className="btn btn-outline btn-block" disabled={state.busy || !email}>
        {state.busy ? "Sending…" : label}
      </button>
    </form>
  );
}

/** One-click demo accounts, shown only when the server runs in DEMO_MODE. */
function DemoLogins() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const data = useSiteConfig();
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const accounts = data?.demo_accounts || [];
  if (accounts.length === 0) return null;

  const tryDemo = async (a) => {
    setBusy(a.email);
    setError("");
    try {
      const u = await login(a.email, a.password);
      navigate(u.is_admin ? "/staff" : "/account", { replace: true });
    } catch (err) {
      setError(err.message);
      setBusy("");
    }
  };

  return (
    <div className="demo-box">
      <strong>Just looking around?</strong>
      <p className="small muted">Use a demo account. No sign-up needed.</p>
      <Alert>{error}</Alert>
      <div className="actions">
        {accounts.map((a) => (
          <button key={a.email} type="button" className="btn btn-outline" disabled={!!busy} onClick={() => tryDemo(a)}>
            {busy === a.email ? "Logging in…" : a.label}
          </button>
        ))}
      </div>
    </div>
  );
}
