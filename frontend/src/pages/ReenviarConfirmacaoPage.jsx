import { useState } from "react";
import { Link } from "react-router-dom";
import { api, extrairErro } from "../lib/api";
import AuthShell from "../components/AuthShell";

export default function ReenviarConfirmacaoPage() {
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
      const resp = await api.post("/auth/reenviar-confirmacao", { email });
      setMensagem(resp.data.mensagem);
    } catch (err) {
      setErro(extrairErro(err, "Não foi possível processar sua solicitação."));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <AuthShell
      eyebrow="MedDiag"
      title="Reenviar confirmação"
      subtitle="Informe o e-mail usado no cadastro para receber um novo link de confirmação."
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
            {enviando ? "Enviando…" : "Reenviar confirmação"}
          </button>
        </form>
      )}

      {!mensagem && (
        <p className="auth-rodape">
          <Link to="/login">Voltar para o login</Link>
        </p>
      )}
    </AuthShell>
  );
}
