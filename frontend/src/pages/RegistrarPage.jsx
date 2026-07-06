import { useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { extrairErro } from "../lib/api";
import AuthShell from "../components/AuthShell";

export default function RegistrarPage() {
  const { registrar } = useAuth();
  const [nome, setNome] = useState("");
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [especialidade, setEspecialidade] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [cadastroConcluido, setCadastroConcluido] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setErro("");
    setEnviando(true);
    try {
      // A conta é criada, mas o acesso só é liberado após confirmar o
      // e-mail — por isso não navegamos para o dashboard aqui.
      await registrar(nome, email, senha, especialidade || undefined);
      setCadastroConcluido(true);
    } catch (err) {
      setErro(extrairErro(err, "Não foi possível criar sua conta."));
    } finally {
      setEnviando(false);
    }
  }

  if (cadastroConcluido) {
    return (
      <AuthShell
        eyebrow="MedDiag"
        title="Quase lá!"
        subtitle="Enviamos um link de confirmação para o seu e-mail."
      >
        <p className="auth-sucesso">
          Sua conta foi criada. Abra sua caixa de entrada e clique no link de
          confirmação para poder fazer login.
        </p>
        <p className="auth-rodape">
          Não recebeu o e-mail? <Link to="/reenviar-confirmacao">Reenviar confirmação</Link>
        </p>
        <p className="auth-rodape">
          <Link to="/login">Voltar para o login</Link>
        </p>
      </AuthShell>
    );
  }

  return (
    <AuthShell
      eyebrow="MedDiag"
      title="Criar sua conta"
      subtitle="Cadastre-se para gerenciar pacientes e executar diagnósticos."
    >
      <form onSubmit={handleSubmit} className="auth-form">
        <label className="auth-field">
          <span>Nome completo</span>
          <input
            type="text"
            required
            autoFocus
            value={nome}
            onChange={(e) => setNome(e.target.value)}
            placeholder="Dra. Ana Souza"
          />
        </label>

        <label className="auth-field">
          <span>E-mail</span>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="voce@exemplo.com"
          />
        </label>

        <label className="auth-field">
          <span>Especialidade (opcional)</span>
          <input
            type="text"
            value={especialidade}
            onChange={(e) => setEspecialidade(e.target.value)}
            placeholder="Clínica Geral"
          />
        </label>

        <label className="auth-field">
          <span>Senha</span>
          <input
            type="password"
            required
            minLength={6}
            value={senha}
            onChange={(e) => setSenha(e.target.value)}
            placeholder="Mínimo 6 caracteres"
          />
        </label>

        {erro && <p className="auth-erro">{erro}</p>}

        <button type="submit" className="auth-botao" disabled={enviando}>
          {enviando ? "Criando conta…" : "Criar conta"}
        </button>
      </form>

      <p className="auth-rodape">
        Já tem conta? <Link to="/login">Entrar</Link>
      </p>
    </AuthShell>
  );
}

