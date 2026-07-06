import { NavLink, Outlet } from "react-router-dom";
import { LayoutDashboard, Users, History, BarChart3, LogOut } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import "./AppLayout.css";

const NAV_ITEMS = [
  { to: "/", label: "Diagnóstico", icon: LayoutDashboard, end: true },
  { to: "/pacientes", label: "Pacientes", icon: Users },
  { to: "/historico", label: "Histórico", icon: History },
  { to: "/estatisticas", label: "Estatísticas", icon: BarChart3 },
];

export default function AppLayout() {
  const { usuario, logout } = useAuth();

  return (
    <div className="app-shell">
      <aside className="app-sidebar">
        <div className="app-brand">
          <svg width="26" height="26" viewBox="0 0 34 34" fill="none">
            <circle cx="17" cy="17" r="16" stroke="currentColor" strokeWidth="1.4" />
            <path d="M17 9V25M9 17H25" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
          </svg>
          <span>MedDiag</span>
        </div>

        <nav className="app-nav">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) => "app-nav-item" + (isActive ? " is-active" : "")}
            >
              <Icon size={17} strokeWidth={1.8} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="app-sidebar-footer">
          <div className="app-user">
            <div className="app-user-avatar">{usuario?.nome?.[0]?.toUpperCase() || "?"}</div>
            <div className="app-user-info">
              <strong>{usuario?.nome}</strong>
              <span>{usuario?.especialidade || usuario?.email}</span>
            </div>
          </div>
          <button className="app-logout" onClick={logout} title="Sair">
            <LogOut size={16} strokeWidth={1.8} />
          </button>
        </div>
      </aside>

      <main className="app-content">
        <Outlet />
      </main>
    </div>
  );
}
