import { BLOOD_GROUPS } from "../api";

const LOW = 5;

export default function StockGrid({ stock }) {
  return (
    <div className="stock-grid">
      {[...stock].sort((a, b) => BLOOD_GROUPS.indexOf(a.blood_group) - BLOOD_GROUPS.indexOf(b.blood_group)).map((s) => (
        <div key={s.id} className={`stock-card ${s.units === 0 ? "empty" : s.units < LOW ? "low" : ""}`}>
          <span className="stock-group">{s.blood_group}</span>
          <span className="stock-units">{s.units}</span>
          <span className="stock-label">{s.units === 0 ? "out of stock" : s.units < LOW ? "running low" : "units"}</span>
        </div>
      ))}
    </div>
  );
}
