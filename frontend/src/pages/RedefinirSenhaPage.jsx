import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, extrairErro } from "../lib/api";
import AuthShell from "../components/AuthShell";

export default function RedefinirSenhaPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const token = searchParams.get("token") || "";

  const [novaSenha, setNovaSenha] = useState("");
  const [confirmarSenha, setConfirmarSenha] = useState("");
  const [erro, setErro] = useState("");
  const [sucesso, setSucesso] = useState(false);
  const [enviando, setEnviando] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setErro("");

    if (!token) {
      setErro("Link de redefinição inválido. Solicite um novo link.");
      return;
    }
    if (novaSenha !== confirmarSenha) {
      setErro("As senhas informadas não coincidem.");
      return;
    }

    setEnviando(true);
    try {
      await api.post("/auth/redefinir-senha", { token, nova_senha: novaSenha });
      setSucesso(true);
      setTimeout(() => navigate("/login", { replace: true }), 2500);
    } catch (err) {
      setErro(extrairErro(err, "Não foi possível redefinir sua senha. O link pode ter expirado."));
    } finally {
      setEnviando(false);
    }
  }

  if (!token) {
    return (
      <AuthShell eyebrow="MedDiag" title="Link inválido" subtitle="">
        <p className="auth-erro">
          Este link de redefinição de senha está incompleto ou inválido.
        </p>
        <p className="auth-rodape">
          <Link to="/esqueci-senha">Solicitar um novo link</Link>
        </p>
      </AuthShell>
    );
  }

  return (
    <AuthShell
      eyebrow="MedDiag"
      title="Redefinir senha"
      subtitle="Escolha uma nova senha para sua conta."
    >
      {sucesso ? (
        <p className="auth-sucesso">
          Senha redefinida com sucesso! Redirecionando para o login…
        </p>
      ) : (
        <form onSubmit={handleSubmit} className="auth-form">
          <label className="auth-field">
            <span>Nova senha</span>
            <input
              type="password"
              required
              autoFocus
              minLength={6}
              value={novaSenha}
              onChange={(e) => setNovaSenha(e.target.value)}
              placeholder="••••••••"
            />
          </label>

          <label className="auth-field">
            <span>Confirmar nova senha</span>
            <input
              type="password"
              required
              minLength={6}
              value={confirmarSenha}
              onChange={(e) => setConfirmarSenha(e.target.value)}
              placeholder="••••••••"
            />
          </label>

          {erro && <p className="auth-erro">{erro}</p>}

          <button type="submit" className="auth-botao" disabled={enviando}>
            {enviando ? "Salvando…" : "Redefinir senha"}
          </button>
        </form>
      )}

      {!sucesso && (
        <p className="auth-rodape">
          <Link to="/login">Voltar para o login</Link>
        </p>
      )}
    </AuthShell>
  );
}
