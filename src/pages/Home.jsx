import { Link } from "react-router-dom";
import { formatDate } from "../api";
import { useAuth } from "../auth/AuthContext";
import StockGrid from "../components/StockGrid";
import { Alert, Spinner } from "../components/ui";
import { useApi } from "../hooks";

export default function Home() {
  const { user } = useAuth();
  const stock = useApi("/stock/", { auth: false });
  const posts = useApi("/posts/?page_size=3", { auth: false });

  return (
    <>
      <section className="hero">
        <h1>Give blood. Save lives.</h1>
        <p>Check what's available right now, register as a donor, or request blood for a patient.</p>
        <div className="actions">
          <Link to={user ? "/donate" : "/register"} className="btn btn-primary">Become a donor</Link>
          <Link to="/request" className="btn btn-outline">Request blood</Link>
        </div>
      </section>

      <section className="card">
        <div className="section-head">
          <h2>Current blood stock</h2>
          <button className="btn btn-ghost btn-sm" onClick={stock.reload}>Refresh</button>
        </div>
        {stock.loading && <Spinner />}
        <Alert>{stock.error?.message}</Alert>
        {stock.data && <StockGrid stock={stock.data} />}
      </section>

      {posts.data?.results?.length > 0 && (
        <section className="card">
          <h2>News & donation camps</h2>
          <div className="posts">
            {posts.data.results.map((p) => (
              <article key={p.id} className="post">
                {p.image && <img src={p.image} alt="" />}
                <div>
                  <h3>{p.title}</h3>
                  <small>{formatDate(p.created_at)}</small>
                  <p>{p.body}</p>
                </div>
              </article>
            ))}
          </div>
        </section>
      )}
    </>
  );
}
