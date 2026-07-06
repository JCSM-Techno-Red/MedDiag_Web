import { createContext, useContext, useState, useCallback, useEffect } from "react";
import { api } from "../lib/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [usuario, setUsuario] = useState(() => {
    const salvo = localStorage.getItem("meddiag_usuario");
    return salvo ? JSON.parse(salvo) : null;
  });
  const [carregando, setCarregando] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem("meddiag_token");
    if (!token) {
      setCarregando(false);
      return;
    }
    api
      .get("/auth/me")
      .then(({ data }) => {
        setUsuario(data);
        localStorage.setItem("meddiag_usuario", JSON.stringify(data));
      })
      .catch(() => {
        localStorage.removeItem("meddiag_token");
        localStorage.removeItem("meddiag_usuario");
        setUsuario(null);
      })
      .finally(() => setCarregando(false));
  }, []);

  const login = useCallback(async (email, senha) => {
    const params = new URLSearchParams();
    params.append("username", email);
    params.append("password", senha);
    const { data } = await api.post("/auth/login", params, {
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
    });
    localStorage.setItem("meddiag_token", data.access_token);
    localStorage.setItem("meddiag_usuario", JSON.stringify(data.usuario));
    setUsuario(data.usuario);
    return data.usuario;
  }, []);

  const registrar = useCallback(async (nome, email, senha, especialidade) => {
    // Desde a Feature 2 (confirmação obrigatória de e-mail), o cadastro
    // NÃO retorna mais um token de acesso — a conta fica pendente até o
    // usuário confirmar o e-mail. Por isso não fazemos login automático
    // aqui; apenas repassamos a mensagem/usuario para a tela de cadastro.
    const { data } = await api.post("/auth/registrar", { nome, email, senha, especialidade });
    return data; // { mensagem, usuario }
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem("meddiag_token");
    localStorage.removeItem("meddiag_usuario");
    setUsuario(null);
  }, []);

  return (
    <AuthContext.Provider value={{ usuario, carregando, login, registrar, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth deve ser usado dentro de AuthProvider");
  return ctx;
}
