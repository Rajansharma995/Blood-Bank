import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

/** Load data from the API with loading / error state and a reload() function. */
export function useApi(path, { auth = true } = {}) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const [tick, setTick] = useState(0);

  useEffect(() => {
    if (!path) return undefined;
    const controller = new AbortController();
    setState((s) => ({ ...s, loading: true, error: null }));
    api(path, { auth, signal: controller.signal })
      .then((data) => setState({ data, error: null, loading: false }))
      .catch((error) => {
        if (error.name !== "AbortError") setState({ data: null, error, loading: false });
      });
    return () => controller.abort();
  }, [path, auth, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, reload };
}

/** Simple controlled-form state + submit handling with server-side field errors. */
export function useForm(initial) {
  const [values, setValues] = useState(initial);
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState("");
  const [code, setCode] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const onChange = (e) => {
    const { name, type, value, checked, files } = e.target;
    setValues((v) => ({ ...v, [name]: type === "checkbox" ? checked : type === "file" ? files[0] || null : value }));
  };

  const submit = (fn) => async (e) => {
    e?.preventDefault();
    setSubmitting(true);
    setErrors({});
    setMessage("");
    setCode("");
    try {
      return await fn(values);
    } catch (err) {
      setErrors(err.errors || {});
      setMessage(err.message || "Something went wrong.");
      setCode(err.code || "");
      return undefined;
    } finally {
      setSubmitting(false);
    }
  };

  return { values, setValues, errors, message, setMessage, code, submitting, onChange, submit };
}

// Public site settings from the API, fetched once and shared by every component.
let configPromise = null;
export function useSiteConfig() {
  const [config, setConfig] = useState(null);
  useEffect(() => {
    configPromise ??= api("/auth/config/", { auth: false }).catch(() => {
      configPromise = null; // try again next time
      return null;
    });
    let alive = true;
    configPromise.then((c) => alive && setConfig(c));
    return () => {
      alive = false;
    };
  }, []);
  return config;
}
