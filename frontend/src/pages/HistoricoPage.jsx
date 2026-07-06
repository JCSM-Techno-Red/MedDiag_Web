import { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { History as HistoryIcon, Search, Scan } from "lucide-react";
import { api, extrairErro } from "../lib/api";
import { PageHeader, EmptyState } from "../components/ui";
import "./HistoricoPage.css";

export default function HistoricoPage() {
  const navigate = useNavigate();
  const [registros, setRegistros] = useState([]);
  const [busca, setBusca] = useState("");
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState("");

  useEffect(() => {
    api
      .get("/diagnostico/historico", { params: { limite: 200 } })
      .then(({ data }) => setRegistros(data))
      .catch((err) => setErro(extrairErro(err)))
      .finally(() => setCarregando(false));
  }, []);

  const filtrados = registros.filter((r) => {
    if (!busca.trim()) return true;
    const termo = busca.toLowerCase();
    return r.paciente_nome.toLowerCase().includes(termo) || (r.top_resultado || "").toLowerCase().includes(termo);
  });

  return (
    <div>
      <PageHeader
        eyebrow="Registros"
        title="Histórico de diagnósticos"
        subtitle={`${registros.length} diagnóstico(s) executado(s)`}
      />

      {erro && <div className="dash-erro">{erro}</div>}

      <div className="card pac-busca-card">
        <Search size={16} strokeWidth={1.8} />
        <input
          type="text"
          placeholder="Buscar por paciente ou diagnóstico…"
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
        />
      </div>

      <div className="card pac-tabela-card">
        {carregando ? (
          <p className="pac-carregando">Carregando histórico…</p>
        ) : filtrados.length === 0 ? (
          <EmptyState
            icon={HistoryIcon}
            title="Nenhum diagnóstico encontrado"
            subtitle="Os diagnósticos executados na tela inicial aparecerão aqui."
          />
        ) : (
          <table className="pac-tabela">
            <thead>
              <tr>
                <th>Data</th>
                <th>Paciente</th>
                <th>Diagnóstico principal</th>
                <th>Compatibilidade</th>
                <th>Mapa corporal</th>
              </tr>
            </thead>
            <tbody>
              {filtrados.map((r) => (
                <tr key={r.id} className="hist-linha-clicavel" onClick={() => navigate(`/historico/${r.id}`)}>
                  <td>{new Date(r.data_hora).toLocaleString("pt-BR")}</td>
                  <td>
                    <Link
                      to={`/pacientes/${r.paciente_id}`}
                      className="pac-link-nome"
                      onClick={(e) => e.stopPropagation()}
                    >
                      {r.paciente_nome}
                    </Link>
                  </td>
                  <td>{r.top_resultado || "—"}</td>
                  <td className="hist-pct">{r.top_porcentagem != null ? `${r.top_porcentagem.toFixed(1)}%` : "—"}</td>
                  <td>
                    {r.regioes_mapa_corporal > 0 ? (
                      <span className="hist-mapa-badge" title={`${r.regioes_mapa_corporal} região(ões) marcada(s)`}>
                        <Scan size={13} strokeWidth={1.8} />
                        {r.regioes_mapa_corporal}
                      </span>
                    ) : (
                      <span className="hist-mapa-vazio">—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
