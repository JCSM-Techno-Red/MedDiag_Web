import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Stethoscope } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { extrairErro } from "../lib/api";
import AuthShell from "../components/AuthShell";

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [emailNaoConfirmado, setEmailNaoConfirmado] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setErro("");
    setEmailNaoConfirmado(false);
    setEnviando(true);
    try {
      await login(email, senha);
      navigate("/", { replace: true });
    } catch (err) {
      const status = err?.response?.status;
      const detalhe = err?.response?.data?.detail || "";
      // Distingue o caso específico de e-mail não confirmado (403) para
      // oferecer diretamente o link de reenvio, em vez de só mostrar erro.
      if (status === 403 && detalhe.toLowerCase().includes("confirmad")) {
        setEmailNaoConfirmado(true);
        setErro(detalhe);
      } else {
        setErro(extrairErro(err, "E-mail ou senha incorretos."));
      }
    } finally {
      setEnviando(false);
    }
  }

  return (
    <AuthShell
      eyebrow="MedDiag"
      title="Entrar na sua conta"
      subtitle="Acesse seus pacientes e o histórico de diagnósticos."
    >
      <form onSubmit={handleSubmit} className="auth-form">
        <label className="auth-field">
          <span>E-mail</span>
          <input
            type="email"
            required
            autoFocus
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="voce@exemplo.com"
          />
        </label>

        <label className="auth-field">
          <span>Senha</span>
          <input
            type="password"
            required
            value={senha}
            onChange={(e) => setSenha(e.target.value)}
            placeholder="••••••••"
          />
        </label>

        <p style={{ margin: "-8px 0 0", textAlign: "right", fontSize: "13.5px" }}>
          <Link to="/esqueci-senha">Esqueci minha senha</Link>
        </p>

        {erro && <p className="auth-erro">{erro}</p>}
        {emailNaoConfirmado && (
          <p className="auth-rodape" style={{ margin: 0 }}>
            <Link to="/reenviar-confirmacao">Reenviar e-mail de confirmação</Link>
          </p>
        )}

        <button type="submit" className="auth-botao" disabled={enviando}>
          {enviando ? "Entrando…" : "Entrar"}
        </button>
      </form>

      <p className="auth-rodape">
        Ainda não tem conta? <Link to="/registrar">Criar conta</Link>
      </p>
    </AuthShell>
  );
}
