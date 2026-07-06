import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { ChevronLeft, ChevronRight, FileDown, Image as ImageIcon, Stethoscope } from "lucide-react";
import { api, extrairErro } from "../lib/api";
import { PageHeader, BadgeSeveridade, EmptyState } from "../components/ui";
import BodyMap from "../components/BodyMap";
import { baixarPdf } from "../lib/pdf";
import "./DashboardPage.css";
import "./DiagnosticoDetalhePage.css";

export default function DiagnosticoDetalhePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [diagnostico, setDiagnostico] = useState(null);
  const [erro, setErro] = useState("");
  const [carregando, setCarregando] = useState(true);
  const [exportandoPdf, setExportandoPdf] = useState(false);
  const [exportandoPng, setExportandoPng] = useState(false);

  useEffect(() => {
    setCarregando(true);
    api
      .get(`/diagnostico/historico/${id}`)
      .then(({ data }) => setDiagnostico(data))
      .catch((err) => setErro(extrairErro(err, "Não foi possível carregar este diagnóstico.")))
      .finally(() => setCarregando(false));
  }, [id]);

  async function exportarPdf() {
    setExportandoPdf(true);
    try {
      await baixarPdf(
        `/diagnostico/historico/${id}/pdf`,
        `diagnostico_${diagnostico?.paciente_nome?.replace(/\s+/g, "_") || "paciente"}.pdf`
      );
    } catch (err) {
      setErro(extrairErro(err, "Não foi possível exportar o PDF."));
    } finally {
      setExportandoPdf(false);
    }
  }

  async function exportarPngMapa() {
    setExportandoPng(true);
    try {
      await baixarPdf(
        `/diagnostico/historico/${id}/mapa-corporal.png`,
        `mapa_corporal_${diagnostico?.paciente_nome?.replace(/\s+/g, "_") || "paciente"}.png`
      );
    } catch (err) {
      setErro(extrairErro(err, "Não foi possível exportar a imagem do mapa corporal."));
    } finally {
      setExportandoPng(false);
    }
  }

  if (carregando) return null;

  if (erro && !diagnostico) {
    return (
      <div className="dash">
        <PageHeader eyebrow="Histórico" title="Diagnóstico" />
        <div className="dash-erro">{erro}</div>
        <button className="btn btn-secondary" onClick={() => navigate("/historico")}>
          <ChevronLeft size={15} strokeWidth={1.8} />
          Voltar ao histórico
        </button>
      </div>
    );
  }

  const temMapa = diagnostico.mapa_corporal && diagnostico.mapa_corporal.length > 0;

  return (
    <div className="dash">
      <PageHeader
        eyebrow="Histórico"
        title={diagnostico.paciente_nome}
        subtitle={`Diagnóstico realizado em ${new Date(diagnostico.data_hora).toLocaleString("pt-BR")}`}
        actions={
          <div className="detalhe-acoes">
            <button className="btn btn-secondary" onClick={() => navigate("/historico")}>
              <ChevronLeft size={15} strokeWidth={1.8} />
              Voltar
            </button>
            <button className="btn btn-secondary" onClick={exportarPdf} disabled={exportandoPdf}>
              <FileDown size={15} strokeWidth={1.8} />
              {exportandoPdf ? "Gerando…" : "Exportar PDF"}
            </button>
          </div>
        }
      />

      {erro && <div className="dash-erro">{erro}</div>}

      <div className="dash-grid">
        <div className="dash-col">
          <section className="card dash-sintomas">
            <div className="dash-sintomas-header">
              <h2>Sintomas avaliados</h2>
              <span className="dash-contador">{diagnostico.sintomas_selecionados.length}</span>
            </div>
            <ul className="detalhe-sintomas-lista">
              {diagnostico.sintomas_selecionados.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ul>
          </section>

          {temMapa && (
            <section className="card dash-mapa-corporal">
              <div className="dash-sintomas-header">
                <h2>Mapa corporal</h2>
                <span className="dash-contador">{diagnostico.mapa_corporal.length} região(ões)</span>
              </div>
              <p className="dash-mapa-subtitulo">
                Regiões exatamente como foram marcadas pelo paciente neste atendimento (somente leitura).
              </p>
              <BodyMap value={diagnostico.mapa_corporal} onChange={() => {}} somenteLeitura />
              <button
                className="btn btn-ghost detalhe-png-btn"
                onClick={exportarPngMapa}
                disabled={exportandoPng}
              >
                <ImageIcon size={14} strokeWidth={1.8} />
                {exportandoPng ? "Gerando imagem…" : "Baixar imagem do mapa (PNG)"}
              </button>
            </section>
          )}
        </div>

        <div className="card dash-resultados">
          <div className="dash-resultados-header">
            <h2 className="dash-resultados-titulo">Resultados</h2>
          </div>

          {diagnostico.resultados.length === 0 ? (
            <EmptyState
              icon={Stethoscope}
              title="Nenhuma compatibilidade encontrada"
              subtitle="Nenhuma doença na base atingiu o limite mínimo de compatibilidade com os sintomas selecionados."
            />
          ) : (
            <ul className="dash-resultado-lista">
              {diagnostico.resultados.map((r) => (
                <li key={r.doenca} className="dash-resultado-item">
                  <div className="dash-resultado-topo">
                    <div className="dash-resultado-nome">
                      <strong>{r.doenca}</strong>
                      <BadgeSeveridade severidade={r.severidade} />
                    </div>
                    <span className="dash-resultado-pct">{r.porcentagem.toFixed(1)}%</span>
                  </div>
                  <div className="dash-resultado-barra">
                    <div
                      className="dash-resultado-barra-fill"
                      style={{ width: `${Math.min(r.porcentagem, 100)}%` }}
                    />
                  </div>
                  <p className="dash-resultado-desc">{r.descricao}</p>
                  <details className="dash-resultado-detalhes">
                    <summary>
                      Ver detalhes <ChevronRight size={13} strokeWidth={2} />
                    </summary>
                    <p className="dash-resultado-tratamento">
                      <strong>Tratamento: </strong>
                      {r.tratamento}
                    </p>
                    <p className="dash-resultado-sintomas-match">
                      <strong>Sintomas correspondentes: </strong>
                      {r.sintomas_correspondentes.join(", ")}
                    </p>
                  </details>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <p className="detalhe-aviso-legal">
        Documento gerado automaticamente pelo MedDiag, ferramenta de apoio à decisão clínica. Não substitui
        avaliação médica profissional.
      </p>
    </div>
  );
}
