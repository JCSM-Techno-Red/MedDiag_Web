import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, extrairErro } from "../lib/api";
import AuthShell from "../components/AuthShell";

export default function ConfirmarEmailPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") || "";

  const [status, setStatus] = useState("carregando"); // carregando | sucesso | erro
  const [mensagem, setMensagem] = useState("");

  // Evita que o React (em modo desenvolvimento, com StrictMode) dispare a
  // confirmação duas vezes: como o token de confirmação só pode ser usado
  // uma única vez, uma segunda chamada com o mesmo token sempre falharia
  // ("token já utilizado"), mesmo a primeira tendo funcionado. O useRef
  // persiste entre as remontagens do StrictMode, diferente de uma variável
  // dentro do efeito.
  const jaSolicitado = useRef(false);

  useEffect(() => {
    if (!token) {
      setStatus("erro");
      setMensagem("Link de confirmação inválido ou incompleto.");
      return;
    }

    if (jaSolicitado.current) return;
    jaSolicitado.current = true;

    api
      .post("/auth/confirmar-email", { token })
      .then((resp) => {
        setStatus("sucesso");
        setMensagem(resp.data.mensagem);
      })
      .catch((err) => {
        setStatus("erro");
        setMensagem(extrairErro(err, "Não foi possível confirmar seu e-mail."));
      });
  }, [token]);

  return (
    <AuthShell eyebrow="MedDiag" title="Confirmação de e-mail" subtitle="">
      {status === "carregando" && <p className="auth-rodape">Confirmando seu e-mail…</p>}
      {status === "sucesso" && <p className="auth-sucesso">{mensagem}</p>}
      {status === "erro" && (
        <>
          <p className="auth-erro">{mensagem}</p>
          <p className="auth-rodape">
            <Link to="/reenviar-confirmacao">Solicitar um novo link</Link>
          </p>
        </>
      )}
      <p className="auth-rodape">
        <Link to="/login">Ir para o login</Link>
      </p>
    </AuthShell>
  );
}

