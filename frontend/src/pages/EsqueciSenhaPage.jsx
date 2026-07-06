import { useState } from "react";
import { Link } from "react-router-dom";
import { api, extrairErro } from "../lib/api";
import AuthShell from "../components/AuthShell";

export default function EsqueciSenhaPage() {
  const [email, setEmail] = useState("");
  const [erro, setErro] = useState("");
  const [mensagem, setMensagem] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setErro("");
    setMensagem("");
    setEnviando(true);
    try {
      const resp = await api.post("/auth/esqueci-senha", { email });
      // A API sempre responde com a mesma mensagem genérica, exista ou
      // não o e-mail cadastrado — não há como (nem deve haver) distinguir
      // os dois casos aqui no frontend.
      setMensagem(resp.data.mensagem);
    } catch (err) {
      setErro(extrairErro(err, "Não foi possível processar sua solicitação. Tente novamente."));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <AuthShell
      eyebrow="MedDiag"
      title="Esqueci minha senha"
      subtitle="Informe o e-mail da sua conta. Se ele estiver cadastrado, enviaremos um link para você redefinir a senha."
    >
      {mensagem ? (
        <>
          <p className="auth-sucesso">{mensagem}</p>
          <p className="auth-rodape">
            <Link to="/login">Voltar para o login</Link>
          </p>
        </>
      ) : (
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

          {erro && <p className="auth-erro">{erro}</p>}

          <button type="submit" className="auth-botao" disabled={enviando}>
            {enviando ? "Enviando…" : "Enviar link de redefinição"}
          </button>
        </form>
      )}

      {!mensagem && (
        <p className="auth-rodape">
          Lembrou a senha? <Link to="/login">Entrar</Link>
        </p>
      )}
    </AuthShell>
  );
}
