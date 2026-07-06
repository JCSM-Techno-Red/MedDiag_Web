import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { ChevronLeft, Save, X } from "lucide-react";
import { api, extrairErro } from "../lib/api";
import { PageHeader } from "../components/ui";
import "./PacienteFormPage.css";

const ABAS = ["Dados Pessoais", "Contato & Endereço", "Emergência & Observações"];

const VAZIO = {
  nome: "", data_nascimento: "", sexo: "", cpf: "", rg: "", estado_civil: "", tipo_sanguineo: "",
  telefone: "", celular: "", email: "",
  cep: "", endereco: "", numero: "", bairro: "", cidade: "", estado: "", pais: "Brasil",
  contato_emergencia_nome: "", contato_emergencia_telefone: "", contato_emergencia_parentesco: "",
  observacoes: "",
};

const ESTADOS_BR = [
  "AC","AL","AP","AM","BA","CE","DF","ES","GO","MA","MT","MS","MG","PA","PB","PR",
  "PE","PI","RJ","RN","RS","RO","RR","SC","SP","SE","TO",
];

export default function PacienteFormPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const editando = Boolean(id);

  const [aba, setAba] = useState(0);
  const [dados, setDados] = useState(VAZIO);
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);
  const [carregando, setCarregando] = useState(editando);

  useEffect(() => {
    if (!editando) return;
    api
      .get(`/pacientes/${id}`)
      .then(({ data }) => setDados({ ...VAZIO, ...data }))
      .catch((err) => setErro(extrairErro(err)))
      .finally(() => setCarregando(false));
  }, [id, editando]);

  function campo(nome) {
    return {
      value: dados[nome] || "",
      onChange: (e) => setDados((prev) => ({ ...prev, [nome]: e.target.value })),
    };
  }

  async function handleSubmit(e) {
    e.preventDefault();
    if (!dados.nome?.trim()) {
      setErro("O nome completo é obrigatório.");
      setAba(0);
      return;
    }
    setErro("");
    setSalvando(true);
    try {
      if (editando) {
        await api.put(`/pacientes/${id}`, dados);
        navigate(`/pacientes/${id}`);
      } else {
        const { data } = await api.post("/pacientes", dados);
        navigate(`/pacientes/${data.id}`);
      }
    } catch (err) {
      setErro(extrairErro(err, "Não foi possível salvar o paciente."));
    } finally {
      setSalvando(false);
    }
  }

  if (carregando) return <p className="pf-carregando">Carregando dados do paciente…</p>;

  return (
    <div className="pf">
      <button className="pf-voltar" onClick={() => navigate(-1)}>
        <ChevronLeft size={16} strokeWidth={2} />
        Voltar
      </button>

      <PageHeader
        eyebrow={editando ? "Edição" : "Cadastro"}
        title={editando ? "Editar paciente" : "Novo paciente"}
        subtitle={editando ? dados.nome : "Preencha os dados do paciente."}
      />

      {erro && <div className="dash-erro">{erro}</div>}

      <form onSubmit={handleSubmit} className="card pf-card">
        <div className="pf-abas">
          {ABAS.map((label, i) => (
            <button
              key={label}
              type="button"
              className={"pf-aba" + (aba === i ? " is-active" : "")}
              onClick={() => setAba(i)}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="pf-conteudo">
          {aba === 0 && (
            <div className="pf-grid">
              <label className="pf-field pf-field-full">
                <span>Nome completo *</span>
                <input type="text" required {...campo("nome")} />
              </label>
              <label className="pf-field">
                <span>Data de nascimento</span>
                <input type="text" placeholder="DD/MM/AAAA" {...campo("data_nascimento")} />
              </label>
              <label className="pf-field">
                <span>Sexo</span>
                <select {...campo("sexo")}>
                  <option value="">Selecione</option>
                  <option>Masculino</option>
                  <option>Feminino</option>
                  <option>Outro</option>
                </select>
              </label>
              <label className="pf-field">
                <span>CPF</span>
                <input type="text" {...campo("cpf")} />
              </label>
              <label className="pf-field">
                <span>RG</span>
                <input type="text" {...campo("rg")} />
              </label>
              <label className="pf-field">
                <span>Estado civil</span>
                <select {...campo("estado_civil")}>
                  <option value="">Selecione</option>
                  <option>Solteiro(a)</option>
                  <option>Casado(a)</option>
                  <option>Divorciado(a)</option>
                  <option>Viúvo(a)</option>
                  <option>União Estável</option>
                </select>
              </label>
              <label className="pf-field">
                <span>Tipo sanguíneo</span>
                <select {...campo("tipo_sanguineo")}>
                  <option value="">Selecione</option>
                  {["A+","A-","B+","B-","AB+","AB-","O+","O-"].map((t) => (
                    <option key={t}>{t}</option>
                  ))}
                </select>
              </label>
            </div>
          )}

          {aba === 1 && (
            <div className="pf-grid">
              <label className="pf-field">
                <span>Telefone</span>
                <input type="text" {...campo("telefone")} />
              </label>
              <label className="pf-field">
                <span>Celular</span>
                <input type="text" {...campo("celular")} />
              </label>
              <label className="pf-field pf-field-full">
                <span>E-mail</span>
                <input type="email" {...campo("email")} />
              </label>
              <label className="pf-field">
                <span>CEP</span>
                <input type="text" {...campo("cep")} />
              </label>
              <label className="pf-field pf-field-full">
                <span>Endereço</span>
                <input type="text" {...campo("endereco")} />
              </label>
              <label className="pf-field">
                <span>Número</span>
                <input type="text" {...campo("numero")} />
              </label>
              <label className="pf-field">
                <span>Bairro</span>
                <input type="text" {...campo("bairro")} />
              </label>
              <label className="pf-field">
                <span>Cidade</span>
                <input type="text" {...campo("cidade")} />
              </label>
              <label className="pf-field">
                <span>Estado</span>
                <select {...campo("estado")}>
                  <option value="">Selecione</option>
                  {ESTADOS_BR.map((uf) => (
                    <option key={uf}>{uf}</option>
                  ))}
                </select>
              </label>
              <label className="pf-field">
                <span>País</span>
                <input type="text" {...campo("pais")} />
              </label>
            </div>
          )}

          {aba === 2 && (
            <div className="pf-grid">
              <label className="pf-field">
                <span>Nome do contato de emergência</span>
                <input type="text" {...campo("contato_emergencia_nome")} />
              </label>
              <label className="pf-field">
                <span>Telefone do contato</span>
                <input type="text" {...campo("contato_emergencia_telefone")} />
              </label>
              <label className="pf-field">
                <span>Parentesco</span>
                <input type="text" {...campo("contato_emergencia_parentesco")} />
              </label>
              <label className="pf-field pf-field-full">
                <span>Observações</span>
                <textarea rows={5} {...campo("observacoes")} />
              </label>
            </div>
          )}
        </div>

        <div className="pf-rodape">
          <button type="button" className="btn btn-ghost" onClick={() => navigate(-1)}>
            <X size={16} strokeWidth={2} />
            Cancelar
          </button>
          <button type="submit" className="btn btn-primary" disabled={salvando}>
            <Save size={16} strokeWidth={2} />
            {salvando ? "Salvando…" : "Salvar paciente"}
          </button>
        </div>
      </form>
    </div>
  );
}
