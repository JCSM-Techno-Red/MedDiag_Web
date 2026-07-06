import { useState, useEffect } from "react";
import { Users, Stethoscope, BookOpen, Search } from "lucide-react";
import { api, extrairErro } from "../lib/api";
import { PageHeader } from "../components/ui";
import "./EstatisticasPage.css";

function CardStat({ icon: Icon, titulo, valor, subtitulo, cor }) {
  return (
    <div className="card stat-card">
      <div className="stat-icone" style={{ background: `var(--${cor}-bg)`, color: `var(--${cor})` }}>
        <Icon size={22} strokeWidth={1.7} />
      </div>
      <div className="stat-texto">
        <span className="stat-titulo">{titulo}</span>
        <strong className="stat-valor">{valor}</strong>
        {subtitulo && <span className="stat-subtitulo">{subtitulo}</span>}
      </div>
    </div>
  );
}

export default function EstatisticasPage() {
  const [stats, setStats] = useState(null);
  const [erro, setErro] = useState("");

  useEffect(() => {
    api
      .get("/estatisticas")
      .then(({ data }) => setStats(data))
      .catch((err) => setErro(extrairErro(err)));
  }, []);

  return (
    <div>
      <PageHeader eyebrow="Visão geral" title="Estatísticas" />

      {erro && <div className="dash-erro">{erro}</div>}

      {stats && (
        <div className="stat-grid">
          <CardStat
            icon={Users}
            titulo="Pacientes cadastrados"
            valor={stats.pacientes_total}
            subtitulo={`${stats.pacientes_ativos} ativos`}
            cor="petrol"
          />
          <CardStat
            icon={Stethoscope}
            titulo="Diagnósticos realizados"
            valor={stats.diagnosticos_total}
            cor="verde"
          />
          <CardStat
            icon={BookOpen}
            titulo="Doenças na base"
            valor={stats.doencas_total}
            subtitulo={`${stats.doencas_fisicas} físicas • ${stats.doencas_mentais} mentais`}
            cor="gold"
          />
          <CardStat
            icon={Search}
            titulo="Sintomas catalogados"
            valor={stats.sintomas_catalogados}
            cor="terracota"
          />
        </div>
      )}
    </div>
  );
}
