import { useState, useMemo, useCallback, useId } from "react";
import { RotateCcw, X, Trash2 } from "lucide-react";
import {
  VISTA,
  VIEWBOX,
  REGIOES_POR_VISTA,
  ESCALA_DOR,
  TIPOS_SINTOMA,
  corPorIntensidade,
  labelIntensidade,
  centroDaForma,
  caminhoArredondado,
} from "../lib/bodyMapRegions";
import "./BodyMap.css";

// Chave única de uma seleção: combina vista + id da região (uma mesma região
// pode ser marcada tanto na frente quanto nas costas, quando aplicável).
function chave(vista, regiaoId) {
  return `${vista}:${regiaoId}`;
}

/**
 * Mapa Corporal Interativo.
 *
 * props:
 *  - value: array de seleções no formato
 *      { regiao_id, regiao_label, lado, vista, intensidade, tipo, observacao, coordenadas, horario }
 *  - onChange(novoArray): chamado sempre que uma região é adicionada, editada ou removida.
 */
export default function BodyMap({ value = [], onChange, somenteLeitura = false }) {
  const uid = useId().replace(/[:]/g, "");
  const idPele = `bmapPele-${uid}`;
  const idPeleHover = `bmapPeleHover-${uid}`;
  const idPeleSel = `bmapPeleSel-${uid}`;
  const idGlow = `bmapGlow-${uid}`;

  const [vista, setVista] = useState(VISTA.FRONTAL);
  const [regiaoAtiva, setRegiaoAtiva] = useState(null); // região aberta no painel de detalhes
  const [rascunho, setRascunho] = useState({ intensidade: 5, tipo: TIPOS_SINTOMA[0], observacao: "" });

  const regioes = REGIOES_POR_VISTA[vista];

  const selecionadosMap = useMemo(() => {
    const m = new Map();
    value.forEach((s) => m.set(chave(s.vista, s.regiao_id), s));
    return m;
  }, [value]);

  const abrirPainel = useCallback(
    (regiao) => {
      if (somenteLeitura) return;
      const existente = selecionadosMap.get(chave(vista, regiao.id));
      setRascunho(
        existente
          ? { intensidade: existente.intensidade, tipo: existente.tipo, observacao: existente.observacao || "" }
          : { intensidade: 5, tipo: TIPOS_SINTOMA[0], observacao: "" }
      );
      setRegiaoAtiva(regiao);
    },
    [selecionadosMap, vista, somenteLeitura]
  );

  function fecharPainel() {
    setRegiaoAtiva(null);
  }

  function confirmarSelecao() {
    if (!regiaoAtiva) return;
    const centro = centroDaForma(regiaoAtiva.shape);
    const nova = {
      regiao_id: regiaoAtiva.id,
      regiao_label: regiaoAtiva.label,
      lado: regiaoAtiva.lado,
      vista,
      intensidade: rascunho.intensidade,
      tipo: rascunho.tipo,
      observacao: rascunho.observacao || null,
      coordenadas: { x: centro.x, y: centro.y },
      horario: new Date().toISOString(),
    };
    const k = chave(vista, regiaoAtiva.id);
    const outros = value.filter((s) => chave(s.vista, s.regiao_id) !== k);
    onChange([...outros, nova]);
    setRegiaoAtiva(null);
  }

  function removerSelecao(regiao) {
    const k = chave(vista, regiao.id);
    onChange(value.filter((s) => chave(s.vista, s.regiao_id) !== k));
    setRegiaoAtiva(null);
  }

  function removerDaLista(sel) {
    onChange(value.filter((s) => chave(s.vista, s.regiao_id) !== chave(sel.vista, sel.regiao_id)));
  }

  function limparTudo() {
    onChange([]);
  }

  function renderShape(regiao, selecionada) {
    const { shape } = regiao;
    const props = {
      className: `bmap-regiao${selecionada ? " bmap-regiao-selecionada" : ""}${somenteLeitura ? " bmap-regiao-leitura" : ""}`,
      onClick: () => abrirPainel(regiao),
      role: somenteLeitura ? undefined : "button",
      tabIndex: somenteLeitura ? -1 : 0,
      "aria-label": `${regiao.label}${selecionada ? " (selecionada)" : ""}`,
      onKeyDown: (e) => {
        if (!somenteLeitura && (e.key === "Enter" || e.key === " ")) {
          e.preventDefault();
          abrirPainel(regiao);
        }
      },
    };

    if (shape.tipo === "ellipse") {
      return <ellipse key={regiao.id} cx={shape.cx} cy={shape.cy} rx={shape.rx} ry={shape.ry} {...props} />;
    }
    if (shape.tipo === "rect") {
      return <rect key={regiao.id} x={shape.x} y={shape.y} width={shape.w} height={shape.h} rx={shape.rx} {...props} />;
    }
    // Polígonos são desenhados em duas camadas: uma base sólida (a forma
    // original, sem arredondar) que garante que nunca sobra um "vão" na
    // cor do papel de fundo entre duas regiões vizinhas, e por cima uma
    // versão de cantos arredondados — só ela reage a clique/hover.
    return (
      <g key={regiao.id}>
        <polygon
          points={shape.pontos.map((p) => p.join(",")).join(" ")}
          className="bmap-regiao-base"
          aria-hidden="true"
        />
        <path d={caminhoArredondado(shape.pontos)} {...props} />
      </g>
    );
  }

  const marcadores = value.filter((s) => s.vista === vista);

  return (
    <div className="bmap">
      <div className="bmap-toolbar">
        <div className="bmap-toggle">
          <button
            type="button"
            className={vista === VISTA.FRONTAL ? "active" : ""}
            onClick={() => setVista(VISTA.FRONTAL)}
          >
            Frente
          </button>
          <button
            type="button"
            className={vista === VISTA.POSTERIOR ? "active" : ""}
            onClick={() => setVista(VISTA.POSTERIOR)}
          >
            Costas
          </button>
        </div>
        {value.length > 0 && !somenteLeitura && (
          <button type="button" className="bmap-limpar" onClick={limparTudo}>
            <RotateCcw size={13} strokeWidth={2} />
            Limpar mapa
          </button>
        )}
      </div>

      <div className="bmap-canvas-wrap">
        <svg
          className="bmap-svg"
          viewBox={VIEWBOX}
          xmlns="http://www.w3.org/2000/svg"
          style={{
            "--bmap-pele": `url(#${idPele})`,
            "--bmap-pele-hover": `url(#${idPeleHover})`,
            "--bmap-pele-sel": `url(#${idPeleSel})`,
            "--bmap-glow": `url(#${idGlow})`,
          }}
        >
          <defs>
            <linearGradient id={idPele} x1="15%" y1="0%" x2="90%" y2="100%">
              <stop offset="0%" stopColor="#F5EAD6" />
              <stop offset="100%" stopColor="#DCC49E" />
            </linearGradient>
            <linearGradient id={idPeleHover} x1="15%" y1="0%" x2="90%" y2="100%">
              <stop offset="0%" stopColor="#F7EEDD" />
              <stop offset="100%" stopColor="#E0B786" />
            </linearGradient>
            <linearGradient id={idPeleSel} x1="15%" y1="0%" x2="90%" y2="100%">
              <stop offset="0%" stopColor="#DC8256" />
              <stop offset="100%" stopColor="#A84A26" />
            </linearGradient>
            <filter id={idGlow} x="-70%" y="-70%" width="240%" height="240%">
              <feDropShadow dx="0" dy="0" stdDeviation="2.6" floodColor="#B5562F" floodOpacity="0.5" />
            </filter>
          </defs>

          <ellipse cx="150" cy="622" rx="72" ry="9" className="bmap-sombra" />

          {regioes.map((regiao) => {
            const selecionada = selecionadosMap.has(chave(vista, regiao.id));
            return renderShape(regiao, selecionada);
          })}

          {marcadores.map((m) => (
            <g key={chave(m.vista, m.regiao_id)} className="bmap-marcador-grupo" pointerEvents="none">
              <circle
                cx={m.coordenadas?.x}
                cy={m.coordenadas?.y}
                r="5"
                fill={corPorIntensidade(m.intensidade)}
                className="bmap-marcador"
              />
              <circle
                cx={m.coordenadas?.x}
                cy={m.coordenadas?.y}
                r="5"
                fill="none"
                stroke={corPorIntensidade(m.intensidade)}
                className="bmap-marcador-pulso"
              />
            </g>
          ))}
        </svg>

        {regiaoAtiva && (
          <div className="bmap-painel">
            <div className="bmap-painel-header">
              <strong>{regiaoAtiva.label}</strong>
              <button type="button" className="bmap-painel-fechar" onClick={fecharPainel} aria-label="Fechar">
                <X size={16} strokeWidth={2} />
              </button>
            </div>

            <div className="bmap-painel-secao">
              <span className="bmap-painel-rotulo">Intensidade da dor</span>
              <div className="bmap-escala">
                {ESCALA_DOR.map((e) => (
                  <button
                    type="button"
                    key={e.valor}
                    className={`bmap-escala-item${rascunho.intensidade === e.valor ? " ativo" : ""}`}
                    style={{ "--cor-escala": corPorIntensidade(e.valor) }}
                    title={e.label}
                    onClick={() => setRascunho((r) => ({ ...r, intensidade: e.valor }))}
                  >
                    {e.valor}
                  </button>
                ))}
              </div>
              <span className="bmap-escala-legenda">{labelIntensidade(rascunho.intensidade)}</span>
            </div>

            <div className="bmap-painel-secao">
              <span className="bmap-painel-rotulo">Tipo de sintoma</span>
              <select
                value={rascunho.tipo}
                onChange={(e) => setRascunho((r) => ({ ...r, tipo: e.target.value }))}
                className="bmap-select"
              >
                {TIPOS_SINTOMA.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>

            <div className="bmap-painel-secao">
              <span className="bmap-painel-rotulo">Observações (opcional)</span>
              <textarea
                className="bmap-textarea"
                rows={2}
                value={rascunho.observacao}
                onChange={(e) => setRascunho((r) => ({ ...r, observacao: e.target.value }))}
                placeholder="Detalhes adicionais sobre este sintoma…"
              />
            </div>

            <div className="bmap-painel-acoes">
              {selecionadosMap.has(chave(vista, regiaoAtiva.id)) && (
                <button type="button" className="btn btn-ghost" onClick={() => removerSelecao(regiaoAtiva)}>
                  <Trash2 size={14} strokeWidth={1.8} />
                  Remover
                </button>
              )}
              <button type="button" className="btn btn-primary" onClick={confirmarSelecao}>
                Salvar região
              </button>
            </div>
          </div>
        )}
      </div>

      {value.length > 0 && (
        <ul className="bmap-lista">
          {value
            .slice()
            .sort((a, b) => b.intensidade - a.intensidade)
            .map((s) => (
              <li key={chave(s.vista, s.regiao_id)} className="bmap-lista-item">
                <span className="bmap-lista-dot" style={{ background: corPorIntensidade(s.intensidade) }} />
                <span className="bmap-lista-texto">
                  <strong>{s.regiao_label}</strong>
                  <span className="bmap-lista-meta">
                    {s.vista === VISTA.FRONTAL ? "Frente" : "Costas"} • {s.tipo} • Intensidade {s.intensidade}/10
                  </span>
                </span>
                <button
                  type="button"
                  className="bmap-lista-remover"
                  onClick={() => removerDaLista(s)}
                  aria-label={`Remover ${s.regiao_label}`}
                  style={somenteLeitura ? { visibility: "hidden" } : undefined}
                  disabled={somenteLeitura}
                >
                  <X size={13} strokeWidth={2} />
                </button>
              </li>
            ))}
        </ul>
      )}
    </div>
  );
}
