import { Link } from "react-router-dom";
import StockGrid from "../../components/StockGrid";
import { Alert, Spinner } from "../../components/ui";
import { useApi } from "../../hooks";

export default function StaffDashboard() {
  const stock = useApi("/stock/");
  const pending = useApi("/requests/?status=pending&page_size=1");
  const emergencies = useApi("/requests/?status=pending&emergency=true&page_size=1");
  const donors = useApi("/donors/?page_size=1");

  return (
    <>
      <h1>Staff dashboard</h1>
      <div className="stat-row">
        <Stat to="/staff/requests" label="Pending requests" value={pending.data?.count} />
        <Stat to="/staff/requests?emergency=true" label="Pending emergencies" value={emergencies.data?.count} urgent />
        <Stat to="/staff/donors" label="Registered donors" value={donors.data?.count} />
      </div>
      <section className="card">
        <div className="section-head">
          <h2>Blood stock</h2>
          <Link to="/staff/stock" className="btn btn-ghost btn-sm">Update stock</Link>
        </div>
        {stock.loading && <Spinner />}
        <Alert>{stock.error?.message}</Alert>
        {stock.data && <StockGrid stock={stock.data} />}
      </section>
      <p className="muted small">
        Staff accounts are created by an administrator in the Django admin (tick "Is admin").
      </p>
    </>
  );
}

function Stat({ to, label, value, urgent }) {
  return (
    <Link to={to} className={`stat ${urgent && value > 0 ? "urgent" : ""}`}>
      <span className="stat-value">{value ?? "…"}</span>
      <span className="stat-label">{label}</span>
    </Link>
  );
}
