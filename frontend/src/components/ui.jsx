import "./ui.css";

export function PageHeader({ eyebrow, title, subtitle, actions }) {
  return (
    <header className="page-header">
      <div>
        {eyebrow && <p className="page-eyebrow">{eyebrow}</p>}
        <h1 className="page-title">{title}</h1>
        {subtitle && <p className="page-subtitle">{subtitle}</p>}
      </div>
      {actions && <div className="page-actions">{actions}</div>}
    </header>
  );
}

const SEVERIDADE_MAP = {
  leve: { label: "Leve", cls: "badge-leve" },
  moderada: { label: "Moderada", cls: "badge-moderada" },
  grave: { label: "Grave", cls: "badge-grave" },
};

export function BadgeSeveridade({ severidade }) {
  const info = SEVERIDADE_MAP[severidade?.toLowerCase()] || { label: severidade, cls: "badge-moderada" };
  return <span className={`badge ${info.cls}`}>{info.label}</span>;
}

export function EmptyState({ icon: Icon, title, subtitle, action }) {
  return (
    <div className="empty-state">
      {Icon && <Icon size={28} strokeWidth={1.5} />}
      <p className="empty-title">{title}</p>
      {subtitle && <p className="empty-subtitle">{subtitle}</p>}
      {action}
    </div>
  );
}
