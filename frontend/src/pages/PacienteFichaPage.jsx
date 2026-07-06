import { useState, useEffect } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import { ChevronLeft, Pencil, Trash2, Stethoscope, FileDown } from "lucide-react";
import { api, extrairErro } from "../lib/api";
import { PageHeader, EmptyState } from "../components/ui";
import { baixarPdf } from "../lib/pdf";
import "./PacienteFichaPage.css";

function Secao({ titulo, campos }) {
  const visiveis = campos.filter(([, v]) => v);
  return (
    <div className="ficha-secao">
      <h3>{titulo}</h3>
      <div className="ficha-card">
        {campos.map(([rotulo, valor]) => (
          <div className="ficha-linha" key={rotulo}>
            <span>{rotulo}</span>
            <strong>{valor || "—"}</strong>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function PacienteFichaPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [paciente, setPaciente] = useState(null);
  const [historico, setHistorico] = useState([]);
  const [erro, setErro] = useState("");
  const [carregando, setCarregando] = useState(true);
  const [exportando, setExportando] = useState(false);

  useEffect(() => {
    Promise.all([
      api.get(`/pacientes/${id}`),
      api.get("/diagnostico/historico", { params: { paciente_id: id, limite: 10 } }),
    ])
      .then(([pacRes, histRes]) => {
        setPaciente(pacRes.data);
        setHistorico(histRes.data);
      })
      .catch((err) => setErro(extrairErro(err)))
      .finally(() => setCarregando(false));
  }, [id]);

  async function excluir() {
    if (!window.confirm(`Excluir definitivamente o paciente "${paciente.nome}"? Esta ação não pode ser desfeita.`)) {
      return;
    }
    try {
      await api.delete(`/pacientes/${id}`);
      navigate("/pacientes");
    } catch (err) {
      setErro(extrairErro(err));
    }
  }

  async function exportarPdf() {
    setExportando(true);
    try {
      await baixarPdf(`/pacientes/${id}/pdf`, `ficha_${paciente.nome.replace(/\s+/g, "_")}.pdf`);
    } catch (err) {
      setErro(extrairErro(err, "Não foi possível exportar o PDF."));
    } finally {
      setExportando(false);
    }
  }

  if (carregando) return <p className="pf-carregando">Carregando ficha…</p>;
  if (erro && !paciente) return <div className="dash-erro">{erro}</div>;
  if (!paciente) return null;

  const endereco = [paciente.endereco, paciente.numero, paciente.bairro,
    paciente.cidade && paciente.estado ? `${paciente.cidade}/${paciente.estado}` : paciente.cidade]
    .filter(Boolean).join(", ");

  return (
    <div className="ficha">
      <button className="pf-voltar" onClick={() => navigate(-1)}>
        <ChevronLeft size={16} strokeWidth={2} />
        Voltar
      </button>

      <PageHeader
        eyebrow={paciente.ativo ? "Paciente ativo" : "Paciente inativo"}
        title={paciente.nome}
        subtitle={[paciente.sexo, paciente.idade ? `${paciente.idade} anos` : null].filter(Boolean).join(" • ")}
        actions={
          <>
            <button className="btn btn-secondary" onClick={exportarPdf} disabled={exportando}>
              <FileDown size={15} strokeWidth={1.8} />
              {exportando ? "Gerando…" : "Exportar PDF"}
            </button>
            <Link to={`/pacientes/${id}/editar`} className="btn btn-secondary">
              <Pencil size={15} strokeWidth={1.8} />
              Editar
            </Link>
            <button className="btn btn-danger-ghost" onClick={excluir}>
              <Trash2 size={15} strokeWidth={1.8} />
              Excluir
            </button>
          </>
        }
      />

      {erro && <div className="dash-erro">{erro}</div>}

      <div className="ficha-grid">
        <div className="ficha-col">
          <Secao
            titulo="Dados pessoais"
            campos={[
              ["CPF", paciente.cpf], ["RG", paciente.rg],
              ["Nascimento", paciente.data_nascimento], ["Estado civil", paciente.estado_civil],
              ["Tipo sanguíneo", paciente.tipo_sanguineo],
            ]}
          />
          <Secao
            titulo="Contato"
            campos={[
              ["Telefone", paciente.telefone], ["Celular", paciente.celular], ["E-mail", paciente.email],
            ]}
          />
          <Secao
            titulo="Endereço"
            campos={[["CEP", paciente.cep], ["Endereço", endereco || null], ["País", paciente.pais]]}
          />
          <Secao
            titulo="Contato de emergência"
            campos={[
              ["Nome", paciente.contato_emergencia_nome],
              ["Telefone", paciente.contato_emergencia_telefone],
              ["Parentesco", paciente.contato_emergencia_parentesco],
            ]}
          />
          {paciente.observacoes && (
            <div className="ficha-secao">
              <h3>Observações</h3>
              <div className="ficha-card ficha-obs">{paciente.observacoes}</div>
            </div>
          )}
        </div>

        <div className="ficha-col">
          <div className="ficha-secao">
            <h3>Histórico de diagnósticos</h3>
            {historico.length === 0 ? (
              <div className="ficha-card">
                <EmptyState
                  icon={Stethoscope}
                  title="Nenhum diagnóstico registrado"
                  subtitle="Os diagnósticos executados para este paciente aparecerão aqui."
                />
              </div>
            ) : (
              <div className="ficha-historico-lista">
                {historico.map((h) => (
                  <div
                    key={h.id}
                    className="ficha-historico-item ficha-historico-clicavel"
                    onClick={() => navigate(`/historico/${h.id}`)}
                  >
                    <div>
                      <strong>{h.top_resultado || "Sem resultado"}</strong>
                      <span>{new Date(h.data_hora).toLocaleString("pt-BR")}</span>
                    </div>
                    <div className="ficha-historico-direita">
                      {h.top_porcentagem != null && (
                        <span className="ficha-historico-pct">{h.top_porcentagem.toFixed(1)}%</span>
                      )}
                      <button
                        className="ficha-historico-pdf-btn"
                        title="Exportar este diagnóstico em PDF"
                        onClick={(e) => {
                          e.stopPropagation();
                          baixarPdf(`/diagnostico/historico/${h.id}/pdf`, `diagnostico_${paciente.nome.replace(/\s+/g, "_")}.pdf`);
                        }}
                      >
                        <FileDown size={14} strokeWidth={1.8} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
