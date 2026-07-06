import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { Search, UserPlus, Users, FileText, Pencil, Power } from "lucide-react";
import { api, extrairErro } from "../lib/api";
import { PageHeader, EmptyState } from "../components/ui";
import "./PacientesPage.css";

export default function PacientesPage() {
  const [pacientes, setPacientes] = useState([]);
  const [busca, setBusca] = useState("");
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState("");

  useEffect(() => {
    carregar();
  }, []);

  function carregar() {
    setCarregando(true);
    api
      .get("/pacientes")
      .then(({ data }) => setPacientes(data))
      .catch((err) => setErro(extrairErro(err)))
      .finally(() => setCarregando(false));
  }

  async function alternarAtivo(id) {
    try {
      await api.patch(`/pacientes/${id}/ativo`);
      carregar();
    } catch (err) {
      setErro(extrairErro(err));
    }
  }

  const filtrados = pacientes.filter((p) => {
    if (!busca.trim()) return true;
    const termo = busca.toLowerCase();
    return p.nome.toLowerCase().includes(termo) || (p.cpf || "").includes(termo);
  });

  return (
    <div>
      <PageHeader
        eyebrow="Cadastro"
        title="Pacientes"
        subtitle={`${pacientes.length} paciente(s) cadastrado(s)`}
        actions={
          <Link to="/pacientes/novo" className="btn btn-primary">
            <UserPlus size={16} strokeWidth={2} />
            Novo paciente
          </Link>
        }
      />

      {erro && <div className="dash-erro">{erro}</div>}

      <div className="card pac-busca-card">
        <Search size={16} strokeWidth={1.8} />
        <input
          type="text"
          placeholder="Buscar por nome ou CPF…"
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
        />
      </div>

      <div className="card pac-tabela-card">
        {carregando ? (
          <p className="pac-carregando">Carregando pacientes…</p>
        ) : filtrados.length === 0 ? (
          <EmptyState
            icon={Users}
            title={busca ? "Nenhum paciente encontrado" : "Nenhum paciente cadastrado"}
            subtitle={busca ? "Tente outro termo de busca." : "Cadastre o primeiro paciente para começar."}
            action={
              !busca && (
                <Link to="/pacientes/novo" className="btn btn-primary" style={{ marginTop: 10 }}>
                  <UserPlus size={16} strokeWidth={2} />
                  Cadastrar paciente
                </Link>
              )
            }
          />
        ) : (
          <table className="pac-tabela">
            <thead>
              <tr>
                <th>Nome</th>
                <th>CPF</th>
                <th>Celular</th>
                <th>Idade</th>
                <th>Status</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {filtrados.map((p) => (
                <tr key={p.id} className={!p.ativo ? "pac-linha-inativa" : ""}>
                  <td>
                    <Link to={`/pacientes/${p.id}`} className="pac-link-nome">
                      {p.nome}
                    </Link>
                  </td>
                  <td>{p.cpf || "—"}</td>
                  <td>{p.celular || p.telefone || "—"}</td>
                  <td>{p.idade || "—"}</td>
                  <td>
                    <span className={`pac-status ${p.ativo ? "pac-status-ativo" : ""}`}>
                      {p.ativo ? "Ativo" : "Inativo"}
                    </span>
                  </td>
                  <td className="pac-acoes">
                    <Link to={`/pacientes/${p.id}`} title="Ver ficha" className="pac-acao-btn">
                      <FileText size={15} strokeWidth={1.8} />
                    </Link>
                    <Link to={`/pacientes/${p.id}/editar`} title="Editar" className="pac-acao-btn">
                      <Pencil size={15} strokeWidth={1.8} />
                    </Link>
                    <button
                      title={p.ativo ? "Desativar" : "Ativar"}
                      className="pac-acao-btn"
                      onClick={() => alternarAtivo(p.id)}
                    >
                      <Power size={15} strokeWidth={1.8} />
                    </button>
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
