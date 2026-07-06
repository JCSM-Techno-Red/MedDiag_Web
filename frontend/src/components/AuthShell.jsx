import "./AuthShell.css";

export default function AuthShell({ eyebrow, title, subtitle, children }) {
  return (
    <div className="auth-screen">
      <div className="auth-mark">
        <svg width="34" height="34" viewBox="0 0 34 34" fill="none">
          <circle cx="17" cy="17" r="16" stroke="currentColor" strokeWidth="1.4" />
          <path d="M17 9V25M9 17H25" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
      </div>

      <div className="auth-card">
        <p className="auth-eyebrow">{eyebrow}</p>
        <h1 className="auth-title">{title}</h1>
        <p className="auth-subtitle">{subtitle}</p>
        {children}
      </div>

      <p className="auth-disclaimer">
        Ferramenta de apoio à decisão clínica. Não substitui avaliação médica profissional.
      </p>
    </div>
  );
}
