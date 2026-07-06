import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { X, Search, UserPlus } from "lucide-react";
import { api } from "../lib/api";
import "./SeletorPaciente.css";

export default function SeletorPaciente({ onSelecionar, onFechar }) {
  const [pacientes, setPacientes] = useState([]);
  const [busca, setBusca] = useState("");
  const [carregando, setCarregando] = useState(true);

  useEffect(() => {
    api
      .get("/pacientes", { params: { apenas_ativos: true } })
      .then(({ data }) => setPacientes(data))
      .finally(() => setCarregando(false));
  }, []);

  const filtrados = pacientes.filter((p) => {
    if (!busca.trim()) return true;
    const termo = busca.toLowerCase();
    return p.nome.toLowerCase().includes(termo) || (p.cpf || "").includes(termo);
  });

  return (
    <div className="modal-overlay" onClick={onFechar}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>Selecionar paciente</h2>
          <button className="modal-close" onClick={onFechar}>
            <X size={18} />
          </button>
        </div>

        <div className="modal-busca">
          <Search size={16} strokeWidth={1.8} />
          <input
            type="text"
            autoFocus
            placeholder="Buscar por nome ou CPF…"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
          />
        </div>

        <div className="modal-lista">
          {carregando ? (
            <p className="modal-vazio">Carregando…</p>
          ) : filtrados.length === 0 ? (
            <p className="modal-vazio">Nenhum paciente encontrado.</p>
          ) : (
            filtrados.map((p) => (
              <button key={p.id} className="modal-item" onClick={() => onSelecionar(p)}>
                <div className="modal-item-avatar">{p.nome[0].toUpperCase()}</div>
                <div className="modal-item-info">
                  <strong>{p.nome}</strong>
                  <span>{p.cpf || "CPF não informado"}{p.idade ? ` • ${p.idade} anos` : ""}</span>
                </div>
              </button>
            ))
          )}
        </div>

        <Link to="/pacientes/novo" className="modal-cadastrar">
          <UserPlus size={15} strokeWidth={1.8} />
          Cadastrar novo paciente
        </Link>
      </div>
    </div>
  );
}
