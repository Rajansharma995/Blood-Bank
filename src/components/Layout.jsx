import { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useSiteConfig } from "../hooks";
import logo from "../image/logo.png";

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const config = useSiteConfig();

  const handleLogout = async () => {
    // Leave protected pages first, otherwise they redirect to /login with a stale "from".
    navigate("/", { replace: true });
    await logout();
  };

  const close = () => setOpen(false);

  return (
    <>
      {config?.demo_mode && (
        <div className="demo-banner" role="note">
          This is a demo project. Please don't enter real personal or medical information.
        </div>
      )}
      <header className="nav">
        <Link to="/" className="brand" onClick={close}>
          <img src={logo} alt="" width="36" height="36" />
          <span>Blood Bank</span>
        </Link>
        <button className="nav-toggle" aria-label="Toggle menu" aria-expanded={open} onClick={() => setOpen(!open)}>
          ☰
        </button>
        <nav className={open ? "open" : ""} onClick={close}>
          <NavLink to="/" end>Home</NavLink>
          <NavLink to="/about">About</NavLink>
          <NavLink to="/why-donate">Why donate</NavLink>
          {user && <NavLink to="/donate">Donate</NavLink>}
          {user && <NavLink to="/request">Request blood</NavLink>}
          {user?.is_admin && <NavLink to="/staff">Staff</NavLink>}
          {user ? (
            <>
              <NavLink to="/account">My account</NavLink>
              <button className="btn btn-ghost btn-sm" onClick={handleLogout}>Log out</button>
            </>
          ) : (
            <>
              <NavLink to="/login">Log in</NavLink>
              <Link to="/register" className="btn btn-primary btn-sm">Register</Link>
            </>
          )}
        </nav>
      </header>
      <main className="container">
        <Outlet />
      </main>
      <footer className="footer">
        <p>© {new Date().getFullYear()} Blood Bank. Every donation can save up to three lives.</p>
      </footer>
    </>
  );
}
