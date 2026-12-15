"use strict";

const NOMES_PRODUTO = {
  "GASOLINA": "Gasolina comum",
  "GASOLINA ADITIVADA": "Gasolina aditivada",
  "ETANOL": "Etanol",
  "DIESEL": "Diesel",
  "DIESEL S10": "Diesel S10",
  "GNV": "GNV",
  "GLP": "GLP (botijão 13 kg)",
};
const ORDEM_PRODUTO = ["GASOLINA", "ETANOL", "DIESEL S10", "DIESEL", "GASOLINA ADITIVADA", "GNV", "GLP"];
const CARTOES = ["GASOLINA", "ETANOL", "DIESEL S10"];

const estado = { dados: null, produto: "GASOLINA", uf: "PR", graficos: {} };

const moeda = (v) => v == null ? "-" : v.toLocaleString("pt-BR", { style: "currency", currency: "BRL", minimumFractionDigits: 2, maximumFractionDigits: 2 });
const numero = (v, casas = 2) => v == null ? "-" : v.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
const dataBR = (iso) => iso ? iso.slice(0, 10).split("-").reverse().join("/") : "-";
const titulo = (t) => (t || "").toLowerCase().replace(/(^|\s|-)\S/g, (l) => l.toUpperCase());
const nomeProduto = (p) => NOMES_PRODUTO[p] || titulo(p);

function variacao(v) {
  if (v == null) return '<span class="vazio">sem semana anterior</span>';
  const classe = v > 0 ? "sobe" : v < 0 ? "desce" : "";
  const sinal = v > 0 ? "+" : "";
  return `<span class="${classe}">${sinal}${numero(v)}%</span> na semana`;
}

function escapar(texto) {
  const div = document.createElement("div");
  div.textContent = texto == null ? "" : String(texto);
  return div.innerHTML;
}

function tabela(id, colunas, linhas, destacar) {
  const el = document.getElementById(id);
  if (!linhas.length) {
    el.innerHTML = '<tr><td class="vazio">Sem dados para este filtro.</td></tr>';
    return;
  }
  const cabecalho = colunas.map((c) => `<th class="${c.num ? "num" : ""}">${c.titulo}</th>`).join("");
  const corpo = linhas.map((l) => {
    const classe = destacar && destacar(l) ? ' class="destaque"' : "";
    const celulas = colunas.map((c) => `<td class="${c.num ? "num" : ""}">${c.valor(l)}</td>`).join("");
    return `<tr${classe}>${celulas}</tr>`;
  }).join("");
  el.innerHTML = `<thead><tr>${cabecalho}</tr></thead><tbody>${corpo}</tbody>`;
}

function serie(produto, escopo) {
  return estado.dados.serie_semanal.filter((r) => r.produto === produto && r.escopo === escopo);
}

function ultimo(lista) { return lista[lista.length - 1]; }

function preencherFiltros() {
  const produtos = [...new Set(estado.dados.serie_semanal.map((r) => r.produto))]
    .sort((a, b) => ORDEM_PRODUTO.indexOf(a) - ORDEM_PRODUTO.indexOf(b));
  const ufs = [...new Set(estado.dados.serie_semanal.map((r) => r.escopo).filter((e) => e !== "BR"))].sort();
  if (!ufs.includes(estado.uf)) estado.uf = ufs[0];

  const selProduto = document.getElementById("filtro-produto");
  selProduto.innerHTML = produtos.map((p) => `<option value="${p}">${nomeProduto(p)}</option>`).join("");
  selProduto.value = estado.produto;
  const selUf = document.getElementById("filtro-uf");
  selUf.innerHTML = ufs.map((u) => `<option value="${u}">${u}</option>`).join("");
  selUf.value = estado.uf;

  selProduto.addEventListener("change", (e) => { estado.produto = e.target.value; atualizar(); });
  selUf.addEventListener("change", (e) => { estado.uf = e.target.value; atualizar(); });
}

function desenharCartoes() {
  const cidade = estado.dados.cidade_destaque;
  const html = CARTOES.map((produto) => {
    const br = ultimo(serie(produto, "BR"));
    const uf = ultimo(serie(produto, estado.uf));
    if (!br) return "";
    return `<div class="cartao">
      <p class="rotulo">${nomeProduto(produto)} - Brasil</p>
      <p class="valor">${moeda(br.preco_medio)}</p>
      <p class="detalhe">${variacao(br.variacao_pct)}</p>
      <p class="detalhe">${estado.uf}: ${uf ? moeda(uf.preco_medio) : "-"}</p>
    </div>`;
  }).join("");
  const postos = estado.dados.postos_cidade.filter((p) => p.produto === estado.produto);
  const extra = postos.length ? `<div class="cartao">
      <p class="rotulo">Mais barato em ${titulo(cidade.municipio)}</p>
      <p class="valor">${moeda(postos[0].valor_venda)}</p>
      <p class="detalhe">${escapar(titulo(postos[0].revenda))}</p>
      <p class="detalhe">${nomeProduto(estado.produto)}, ${dataBR(postos[0].data_coleta)}</p>
    </div>` : "";
  document.getElementById("cartoes").innerHTML = html + extra;
}

function graficoLinha() {
  const br = serie(estado.produto, "BR");
  const uf = serie(estado.produto, estado.uf);
  const semanas = [...new Set([...br, ...uf].map((r) => r.semana))].sort();
  const valores = (lista) => semanas.map((s) => (lista.find((r) => r.semana === s) || {}).preco_medio ?? null);
  const config = {
    type: "line",
    data: {
      labels: semanas.map(dataBR),
      datasets: [
        { label: "Brasil", data: valores(br), borderColor: "#1f3a5c", backgroundColor: "#1f3a5c", tension: .25, spanGaps: true },
        { label: estado.uf, data: valores(uf), borderColor: "#2f6fb3", backgroundColor: "#2f6fb3", borderDash: [6, 4], tension: .25, spanGaps: true },
      ],
    },
    options: {
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: { tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${moeda(c.parsed.y)}` } } },
      scales: { y: { ticks: { callback: (v) => moeda(v) } } },
    },
  };
  desenhar("grafico-serie", config);
}

function graficoUf() {
  const linhas = estado.dados.dispersao_uf.filter((r) => r.produto === estado.produto).sort((a, b) => b.media - a.media);
  const config = {
    type: "bar",
    data: {
      labels: linhas.map((r) => r.uf),
      datasets: [{
        label: "Preço médio",
        data: linhas.map((r) => r.media),
        backgroundColor: linhas.map((r) => r.uf === estado.uf ? "#2f6fb3" : "#9fb6d1"),
      }],
    },
    options: {
      maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => moeda(c.parsed.y) } } },
      scales: { y: { beginAtZero: false, ticks: { callback: (v) => moeda(v) } } },
    },
  };
  desenhar("grafico-uf", config);
}

function desenhar(id, config) {
  if (typeof Chart === "undefined") return;
  if (estado.graficos[id]) estado.graficos[id].destroy();
  estado.graficos[id] = new Chart(document.getElementById(id), config);
}

function tabelas() {
  const d = estado.dados;
  const produto = estado.produto;
  document.getElementById("paridade-ref").textContent = `${Math.round(d.paridade_referencia * 100)}%`;
  document.getElementById("titulo-postos").textContent = `Postos mais baratos em ${titulo(d.cidade_destaque.municipio)}`;

  tabela("tabela-paridade", [
    { titulo: "UF", valor: (l) => l.uf },
    { titulo: "Etanol", num: true, valor: (l) => moeda(l.etanol) },
    { titulo: "Gasolina", num: true, valor: (l) => moeda(l.gasolina) },
    { titulo: "Relação", num: true, valor: (l) => `${numero(l.relacao * 100, 1)}%` },
    { titulo: "Compensa", valor: (l) => `<span class="selo ${l.compensa.toLowerCase()}">${titulo(l.compensa)}</span>` },
  ], d.paridade_etanol, (l) => l.uf === estado.uf);

  tabela("tabela-postos", [
    { titulo: "#", valor: (l) => l.posicao },
    { titulo: "Posto", valor: (l) => `${escapar(titulo(l.revenda))}<br><span class="nota">${escapar(titulo(l.bairro))} - ${escapar(titulo(l.bandeira))}</span>` },
    { titulo: "Preço", num: true, valor: (l) => moeda(l.valor_venda) },
    { titulo: "Coleta", num: true, valor: (l) => dataBR(l.data_coleta) },
  ], d.postos_cidade.filter((l) => l.produto === produto));

  const colunasRanking = [
    { titulo: "#", valor: (l) => l.posicao },
    { titulo: "Município", valor: (l) => `${escapar(titulo(l.municipio))} (${l.uf})` },
    { titulo: "Preço médio", num: true, valor: (l) => moeda(l.preco_medio) },
    { titulo: "Coletas", num: true, valor: (l) => l.coletas },
  ];
  const ranking = d.ranking_municipios.filter((l) => l.produto === produto);
  const ehCidade = (l) => l.uf === d.cidade_destaque.uf && l.municipio === d.cidade_destaque.municipio;
  tabela("tabela-baratos", colunasRanking, ranking.filter((l) => l.grupo === "barato"), ehCidade);
  tabela("tabela-caros", colunasRanking, ranking.filter((l) => l.grupo === "caro"), ehCidade);

  tabela("tabela-dispersao", [
    { titulo: "UF", valor: (l) => l.uf },
    { titulo: "Menor", num: true, valor: (l) => moeda(l.minimo) },
    { titulo: "Maior", num: true, valor: (l) => moeda(l.maximo) },
    { titulo: "Diferença", num: true, valor: (l) => moeda(l.amplitude) },
    { titulo: "Variação", num: true, valor: (l) => `${numero(l.coef_variacao_pct, 1)}%` },
  ], d.dispersao_uf.filter((l) => l.produto === produto).sort((a, b) => b.amplitude - a.amplitude),
  (l) => l.uf === estado.uf);

  tabela("tabela-bandeiras", [
    { titulo: "Bandeira", valor: (l) => escapar(titulo(l.bandeira)) },
    { titulo: "Preço médio", num: true, valor: (l) => moeda(l.preco_medio) },
    { titulo: "Vs. média", num: true, valor: (l) => `<span class="${l.diferenca_pct > 0 ? "sobe" : "desce"}">${l.diferenca_pct > 0 ? "+" : ""}${numero(l.diferenca_pct)}%</span>` },
    { titulo: "Coletas", num: true, valor: (l) => l.coletas },
  ], d.bandeiras.filter((l) => l.produto === produto));

  const motivos = (l) => {
    const r = (l.detalhes && l.detalhes.rejeicoes) || {};
    const itens = Object.entries(r).map(([m, n]) => `${m.replace(/_/g, " ")}: ${n}`);
    if (l.detalhes && l.detalhes.erro) itens.push(escapar(l.detalhes.erro));
    return itens.length ? itens.join("<br>") : "-";
  };
  tabela("tabela-execucoes", [
    { titulo: "Execução", valor: (l) => `#${l.id} em ${dataBR(l.iniciado_em)}` },
    { titulo: "Status", valor: (l) => `<span class="selo ${l.status}">${titulo(l.status)}</span>` },
    { titulo: "Lidas", num: true, valor: (l) => l.linhas_lidas.toLocaleString("pt-BR") },
    { titulo: "Aceitas", num: true, valor: (l) => l.aceitas.toLocaleString("pt-BR") },
    { titulo: "Novas", num: true, valor: (l) => l.inseridas.toLocaleString("pt-BR") },
    { titulo: "Rejeitadas", valor: motivos },
  ], d.resumo.execucoes);
}

function atualizar() {
  desenharCartoes();
  graficoLinha();
  graficoUf();
  tabelas();
}

async function iniciar() {
  try {
    const resposta = await fetch("data/painel.json", { cache: "no-store" });
    if (!resposta.ok) throw new Error(`HTTP ${resposta.status}`);
    estado.dados = await resposta.json();
  } catch (erro) {
    document.getElementById("atualizacao").textContent = "Não foi possível carregar os dados do painel.";
    return;
  }
  const t = estado.dados.resumo.totais;
  document.getElementById("atualizacao").textContent =
    `Histórico de ${t.semanas} semanas (até ${dataBR(t.ultima_semana)}): ` +
    `${t.coletas.toLocaleString("pt-BR")} preços coletados em ${t.municipios.toLocaleString("pt-BR")} municípios. ` +
    `Última coleta em ${dataBR(t.ultima_coleta)}. Painel gerado em ${dataBR(estado.dados.gerado_em)}.`;
  document.getElementById("aviso-demonstracao").hidden = !estado.dados.demonstracao;
  preencherFiltros();
  atualizar();
}

document.addEventListener("DOMContentLoaded", iniciar);
