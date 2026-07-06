import { useState, useEffect, useMemo, useCallback } from "react";
import { Link } from "react-router-dom";
import { Search, UserRound, Play, X, Stethoscope, ChevronRight, FileDown } from "lucide-react";
import { api, extrairErro } from "../lib/api";
import { PageHeader, BadgeSeveridade, EmptyState } from "../components/ui";
import SeletorPaciente from "../components/SeletorPaciente";
import BodyMap from "../components/BodyMap";
import { baixarPdf } from "../lib/pdf";
import "./DashboardPage.css";

export default function DashboardPage() {
  const [sintomasCatalogo, setSintomasCatalogo] = useState({ fisicos: [], mentais: [] });
  const [busca, setBusca] = useState("");
  const [selecionados, setSelecionados] = useState(new Set());
  const [pacienteAtual, setPacienteAtual] = useState(null);
  const [seletorAberto, setSeletorAberto] = useState(false);
  const [resultados, setResultados] = useState(null);
  const [diagnosticoId, setDiagnosticoId] = useState(null);
  const [mapaCorporal, setMapaCorporal] = useState([]);
  const [exportando, setExportando] = useState(false);
  const [executando, setExecutando] = useState(false);
  const [erro, setErro] = useState("");

  useEffect(() => {
    api.get("/sintomas").then(({ data }) => setSintomasCatalogo(data));
  }, []);

  const listaCompleta = useMemo(() => {
    const todos = [...sintomasCatalogo.fisicos, ...sintomasCatalogo.mentais];
    return [...new Set(todos)].sort((a, b) => a.localeCompare(b, "pt-BR"));
  }, [sintomasCatalogo]);

  const listaFiltrada = useMemo(() => {
    if (!busca.trim()) return listaCompleta;
    const termo = busca.toLowerCase();
    return listaCompleta.filter((s) => s.toLowerCase().includes(termo));
  }, [listaCompleta, busca]);

  const toggleSintoma = useCallback((sintoma) => {
    setSelecionados((prev) => {
      const novo = new Set(prev);
      if (novo.has(sintoma)) novo.delete(sintoma);
      else novo.add(sintoma);
      return novo;
    });
  }, []);

  function limparSintomas() {
    setSelecionados(new Set());
    setMapaCorporal([]);
    setResultados(null);
    setDiagnosticoId(null);
  }

  function selecionarTodosVisiveis() {
    setSelecionados((prev) => {
      const novo = new Set(prev);
      listaFiltrada.forEach((s) => novo.add(s));
      return novo;
    });
  }

  async function executarDiagnostico() {
    if (!pacienteAtual) {
      setErro("Selecione um paciente antes de executar o diagnóstico.");
      return;
    }
    if (selecionados.size === 0 && mapaCorporal.length === 0) {
      setErro("Selecione ao menos um sintoma ou marque uma região no mapa corporal.");
      return;
    }
    setErro("");
    setExecutando(true);
    try {
      const { data } = await api.post("/diagnostico/executar", {
        paciente_id: pacienteAtual.id,
        sintomas: Array.from(selecionados),
        mapa_corporal: mapaCorporal,
      });
      setResultados(data.resultados);
      setDiagnosticoId(data.id);
    } catch (err) {
      setErro(extrairErro(err, "Não foi possível executar o diagnóstico."));
    } finally {
      setExecutando(false);
    }
  }

  async function exportarPdf() {
    if (!diagnosticoId) return;
    setExportando(true);
    try {
      await baixarPdf(
        `/diagnostico/historico/${diagnosticoId}/pdf`,
        `diagnostico_${pacienteAtual?.nome?.replace(/\s+/g, "_") || "paciente"}.pdf`
      );
    } catch (err) {
      setErro(extrairErro(err, "Não foi possível exportar o PDF."));
    } finally {
      setExportando(false);
    }
  }

  return (
    <div className="dash">
      <PageHeader
        eyebrow="Avaliação"
        title="Diagnóstico por sintomas"
        subtitle="Selecione um paciente e os sintomas observados para calcular a compatibilidade com a base de doenças."
      />

      {erro && <div className="dash-erro">{erro}</div>}

      <div className="dash-grid">
        {/* Coluna esquerda: paciente + sintomas */}
        <div className="dash-col">
          <section className="card dash-paciente">
            {pacienteAtual ? (
              <div className="dash-paciente-selecionado">
                <div className="dash-paciente-avatar">
                  <UserRound size={20} strokeWidth={1.7} />
                </div>
                <div className="dash-paciente-info">
                  <strong>{pacienteAtual.nome}</strong>
                  <span>
                    {pacienteAtual.sexo || "—"}
                    {pacienteAtual.idade ? ` • ${pacienteAtual.idade} anos` : ""}
                  </span>
                </div>
                <button className="btn btn-secondary" onClick={() => setSeletorAberto(true)}>
                  Trocar
                </button>
              </div>
            ) : (
              <div className="dash-paciente-vazio">
                <span>Nenhum paciente selecionado</span>
                <button className="btn btn-primary" onClick={() => setSeletorAberto(true)}>
                  Selecionar paciente
                </button>
              </div>
            )}
          </section>

          <section className="card dash-sintomas">
            <div className="dash-sintomas-header">
              <h2>Sintomas</h2>
              <span className="dash-contador">{selecionados.size} selecionado(s)</span>
            </div>

            <div className="dash-busca">
              <Search size={16} strokeWidth={1.8} />
              <input
                type="text"
                placeholder="Buscar sintoma…"
                value={busca}
                onChange={(e) => setBusca(e.target.value)}
              />
            </div>

            <div className="dash-lista-sintomas">
              {listaFiltrada.length === 0 ? (
                <p className="dash-sem-sintomas">Nenhum sintoma encontrado para "{busca}".</p>
              ) : (
                listaFiltrada.map((sintoma) => (
                  <label key={sintoma} className="dash-sintoma-item">
                    <input
                      type="checkbox"
                      checked={selecionados.has(sintoma)}
                      onChange={() => toggleSintoma(sintoma)}
                    />
                    <span>{sintoma}</span>
                  </label>
                ))
              )}
            </div>

            <div className="dash-sintomas-footer">
              <button className="btn btn-ghost" onClick={selecionarTodosVisiveis}>
                Selecionar visíveis
              </button>
              <button className="btn btn-ghost" onClick={limparSintomas}>
                Limpar tudo
              </button>
            </div>
          </section>

          <section className="card dash-mapa-corporal">
            <div className="dash-sintomas-header">
              <h2>Mapa corporal</h2>
              <span className="dash-contador">{mapaCorporal.length} região(ões)</span>
            </div>
            <p className="dash-mapa-subtitulo">
              Toque no boneco para indicar exatamente onde o paciente sente dor ou outro sintoma.
            </p>
            <BodyMap value={mapaCorporal} onChange={setMapaCorporal} />
          </section>

          <button
            className="btn btn-primary dash-executar"
            onClick={executarDiagnostico}
            disabled={executando}
          >
            <Play size={16} strokeWidth={2} fill="currentColor" />
            {executando ? "Avaliando…" : "Executar diagnóstico"}
          </button>
        </div>

        {/* Coluna direita: resultados */}
        <div className="card dash-resultados">
          <div className="dash-resultados-header">
            <h2 className="dash-resultados-titulo">Resultados</h2>
            {resultados && resultados.length > 0 && diagnosticoId && (
              <button className="btn btn-secondary" onClick={exportarPdf} disabled={exportando}>
                <FileDown size={15} strokeWidth={1.8} />
                {exportando ? "Gerando…" : "Exportar PDF"}
              </button>
            )}
          </div>

          {!resultados ? (
            <EmptyState
              icon={Stethoscope}
              title="Nenhum diagnóstico executado"
              subtitle="Selecione um paciente e os sintomas observados, depois execute o diagnóstico para ver as doenças compatíveis."
            />
          ) : resultados.length === 0 ? (
            <EmptyState
              icon={Stethoscope}
              title="Nenhuma compatibilidade encontrada"
              subtitle="Nenhuma doença na base atingiu o limite mínimo de compatibilidade com os sintomas selecionados."
            />
          ) : (
            <ul className="dash-resultado-lista">
              {resultados.map((r) => (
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

      {seletorAberto && (
        <SeletorPaciente
          onSelecionar={(p) => {
            setPacienteAtual(p);
            setSeletorAberto(false);
          }}
          onFechar={() => setSeletorAberto(false)}
        />
      )}
    </div>
  );
}
