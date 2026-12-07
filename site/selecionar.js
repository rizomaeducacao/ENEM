const CORES = { A: "#e74c3c", B: "#2ecc71", C: "#3498db", D: "#f39c12", E: "#9b59b6" };
const LETRAS = ["A", "B", "C", "D", "E"];
const AREAS_ORDEM = ["LC", "CH", "CN", "MT"];
const AREAS_NOME = {
  LC: "Linguagens, Códigos e suas Tecnologias",
  CH: "Ciências Humanas e suas Tecnologias",
  CN: "Ciências da Natureza e suas Tecnologias",
  MT: "Matemática e suas Tecnologias"
};
const LS_CHAVE = "enem-selecao-v1";
const RAW_BASE = "https://raw.githubusercontent.com/rizomaeducacao/ENEM/main/dados/questoes";

let questoes = [];
let base = "../dados/questoes";
let selecao = new Set();
let chartBarras = null;
let chartProf = null;
let detalheAtual = null;

const $ = id => document.getElementById(id);

function chave(q) { return `${q.ano}/${q.area}/${q.numero_na_prova}`; }

function norm(s) {
  return String(s ?? "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
}

function termos(s) { return norm(s).split(/\s+/).filter(Boolean); }

function textoCompleto(q) {
  const partes = [q.ano, q.numero_na_prova, q.co_item, q.area, q.area_nome, q.gabarito,
    q.comando, q.texto_base, q.assunto, q.habilidade, q.competencia,
    ...Object.values(q.alternativas || {})];
  return norm(partes.join(" "));
}

function textoAssunto(q) {
  const partes = [q.assunto, q.habilidade, q.competencia, q.comando, q.texto_base,
    ...Object.values(q.alternativas || {})];
  return norm(partes.join(" "));
}

function corresponde(texto, consulta) {
  return termos(consulta).every(t => texto.includes(t));
}

function dificuldadeDe(b) {
  if (b == null) return null;
  if (b < -0.5) return { valor: "facil", rotulo: "Fácil" };
  if (b > 0.5) return { valor: "dificil", rotulo: "Difícil" };
  return { valor: "media", rotulo: "Média" };
}

function pctAcerto(q) {
  const p = (q.proporcao_alternativas || {})[q.gabarito];
  return p == null ? null : Math.round(p * 100);
}

async function getJSON(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url + " → " + r.status);
  return r.json();
}

async function getQuestao(url) {
  const r = await fetch(url);
  if (!r.ok) return null;
  const texto = await r.text();
  return JSON.parse(texto.replace(/: NaN/g, ": null"));
}

async function resolverBase() {
  try {
    await getJSON("../dados/questoes/indice.json");
    return "../dados/questoes";
  } catch {
    return RAW_BASE;
  }
}

async function carregar() {
  base = await resolverBase();
  const indice = await getJSON(base + "/indice.json");
  const entradas = [];
  for (const ano of Object.keys(indice)) {
    for (const area of Object.keys(indice[ano])) {
      for (const n of indice[ano][area]) entradas.push([ano, area, n]);
    }
  }
  const carregadas = await Promise.all(entradas.map(async ([ano, area, n]) => {
    const q = await getQuestao(`${base}/${ano}/${area}/${n}.json`);
    if (q) q._n = n;
    return q;
  }));
  questoes = carregadas.filter(Boolean);
  montarFiltroAno(indice);
  montarFiltroAreas();
  $("contador-resultado").textContent = `${questoes.length} questões carregadas`;
  render();
}

function montarFiltroAno(indice) {
  const sel = $("filtro-ano");
  sel.innerHTML = "";
  sel.add(new Option("Todos os anos", ""));
  Object.keys(indice).sort((a, b) => b - a).forEach(a => sel.add(new Option(a, a)));
}

function montarFiltroAreas() {
  const div = $("filtro-areas");
  div.innerHTML = "";
  for (const area of AREAS_ORDEM) {
    const label = document.createElement("label");
    label.className = "chip ativo";
    const input = document.createElement("input");
    input.type = "checkbox";
    input.value = area;
    input.checked = true;
    input.addEventListener("change", () => {
      label.classList.toggle("ativo", input.checked);
      render();
    });
    label.appendChild(input);
    label.appendChild(document.createTextNode(`${area} · ${AREAS_NOME[area] || area}`));
    div.appendChild(label);
  }
}

function areasMarcadas() {
  return [...document.querySelectorAll("#filtro-areas input:checked")].map(i => i.value);
}

function filtrar() {
  const ano = $("filtro-ano").value;
  const areas = areasMarcadas();
  const dif = $("filtro-dificuldade").value;
  const assunto = $("filtro-assunto").value;
  const busca = $("filtro-busca").value;
  return questoes.filter(q => {
    if (ano && String(q.ano) !== ano) return false;
    if (!areas.includes(q.area)) return false;
    const d = dificuldadeDe(q.tri ? q.tri.b_dificuldade : null);
    if (dif && (!d || d.valor !== dif)) return false;
    if (assunto && !corresponde(textoAssunto(q), assunto)) return false;
    if (busca && !corresponde(textoCompleto(q), busca)) return false;
    return true;
  });
}

function ordenar(lista) {
  const ordem = $("filtro-ordem").value;
  const copia = [...lista];
  if (ordem === "facil") copia.sort((a, b) => (a.tri?.b_dificuldade ?? 0) - (b.tri?.b_dificuldade ?? 0));
  else if (ordem === "dificil") copia.sort((a, b) => (b.tri?.b_dificuldade ?? 0) - (a.tri?.b_dificuldade ?? 0));
  else if (ordem === "discriminacao") copia.sort((a, b) => (b.tri?.a_discriminacao ?? 0) - (a.tri?.a_discriminacao ?? 0));
  else copia.sort((a, b) => (b.ano - a.ano) || AREAS_ORDEM.indexOf(a.area) - AREAS_ORDEM.indexOf(b.area) || (a.numero_na_prova - b.numero_na_prova));
  return copia;
}

function seloDificuldade(q) {
  const d = dificuldadeDe(q.tri ? q.tri.b_dificuldade : null);
  if (!d) return "";
  return `<span class="selo selo-${d.valor}">${d.rotulo}</span>`;
}

function render() {
  const lista = ordenar(filtrar());
  $("contador-resultado").textContent = `${lista.length} de ${questoes.length} questões`;
  $("sem-resultados").hidden = lista.length > 0;
  const grade = $("lista-questoes");
  grade.innerHTML = "";
  for (const q of lista) grade.appendChild(montarCartao(q));
  atualizarSelecaoUI();
}

function montarCartao(q) {
  const art = document.createElement("article");
  art.className = "cartao" + (selecao.has(chave(q)) ? " selecionada" : "");
  art.dataset.chave = chave(q);

  const acerto = pctAcerto(q);
  const a = q.tri ? q.tri.a_discriminacao : null;
  const snip = q.comando || q.texto_base || "Texto desta questão ainda não cadastrado.";

  art.innerHTML = `
    <h3>ENEM ${q.ano} · ${q.area} · Q${q.numero_na_prova}</h3>
    <div class="metas">
      ${seloDificuldade(q)}
      ${acerto != null ? `<span class="selo selo-info">acerto ${acerto}%</span>` : ""}
      ${a != null ? `<span class="selo selo-info">discriminação ${Number(a).toFixed(2)}</span>` : ""}
      <span class="selo selo-info">co_item ${q.co_item}</span>
    </div>
    <p class="snippet">${snip}</p>
    <div class="acoes"><button type="button" class="botao-primario" data-acao="selecionar">${selecao.has(chave(q)) ? "✓ Selecionada" : "＋ Selecionar"}</button></div>`;

  art.addEventListener("click", ev => {
    if (ev.target.closest("button")) return;
    abrirDetalhe(q);
  });
  art.querySelector("button").addEventListener("click", ev => {
    ev.stopPropagation();
    alternarSelecao(q);
  });
  return art;
}

function alternarSelecao(q) {
  const k = chave(q);
  if (selecao.has(k)) selecao.delete(k); else selecao.add(k);
  localStorage.setItem(LS_CHAVE, JSON.stringify([...selecao]));
  render();
  if (detalheAtual && chave(detalheAtual) === k) atualizarBotaoDetalhe();
}

function atualizarSelecaoUI() {
  $("contador-selecao").textContent = selecao.size;
  const ul = $("lista-selecao");
  ul.innerHTML = "";
  for (const k of selecao) {
    const q = questoes.find(x => chave(x) === k);
    if (!q) continue;
    const li = document.createElement("li");
    li.innerHTML = `<span>ENEM ${q.ano} · ${q.area} · Q${q.numero_na_prova}</span>`;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "botao-icone";
    btn.textContent = "×";
    btn.title = "Remover";
    btn.addEventListener("click", () => alternarSelecao(q));
    li.appendChild(btn);
    ul.appendChild(li);
  }
}

function abrirDetalhe(q) {
  detalheAtual = q;
  $("detalhe-titulo").textContent = `ENEM ${q.ano} · ${q.area} · Q${q.numero_na_prova}`;

  const acerto = pctAcerto(q);
  const metas = $("detalhe-metas");
  metas.innerHTML = `${seloDificuldade(q)}` +
    (acerto != null ? `<span class="selo selo-info">acerto ${acerto}%</span>` : "") +
    `<span class="selo selo-info">co_item ${q.co_item}</span>`;

  $("detalhe-texto-base").textContent = q.texto_base || "(texto base ainda não alimentado)";
  $("detalhe-comando").textContent = q.comando ? "Comando: " + q.comando : "";

  const ul = $("detalhe-alternativas");
  ul.innerHTML = "";
  for (const l of LETRAS) {
    const li = document.createElement("li");
    li.textContent = `${l}) ${q.alternativas[l] || "—"}` + (l === q.gabarito ? "  ✓ gabarito" : "");
    if (l === q.gabarito) li.className = "gabarito";
    ul.appendChild(li);
  }
  $("detalhe-gabarito").textContent = q.gabarito || "—";

  const img = $("detalhe-imagem");
  if (q.imagem && q.imagem.url_publica) { img.src = q.imagem.url_publica; img.hidden = false; }
  else img.hidden = true;

  $("detalhe-tri-a").textContent = q.tri?.a_discriminacao ?? "—";
  $("detalhe-tri-b").textContent = q.tri?.b_dificuldade ?? "—";
  $("detalhe-tri-c").textContent = q.tri?.c_chute ?? "—";
  $("detalhe-respondentes").textContent = q.total_respondentes != null ? `${q.total_respondentes} respondentes` : "";

  atualizarBotaoDetalhe();
  $("modal").hidden = false;
  document.body.style.overflow = "hidden";
  montarGraficos(q);
}

function atualizarBotaoDetalhe() {
  const btn = $("detalhe-selecionar");
  const marcada = detalheAtual && selecao.has(chave(detalheAtual));
  btn.textContent = marcada ? "✓ Na seleção (clique para remover)" : "＋ Adicionar à seleção";
}

function fecharDetalhe() {
  $("modal").hidden = true;
  document.body.style.overflow = "";
  detalheAtual = null;
  if (chartBarras) { chartBarras.destroy(); chartBarras = null; }
  if (chartProf) { chartProf.destroy(); chartProf = null; }
}

function montarGraficos(q) {
  if (!window.Chart) return;
  if (chartBarras) chartBarras.destroy();
  if (chartProf) chartProf.destroy();

  const dadosProp = LETRAS.map(l => ((q.proporcao_alternativas || {})[l] || 0) * 100);
  chartBarras = new Chart($("grafico-barras"), {
    type: "bar",
    data: { labels: LETRAS, datasets: [{ label: "% dos candidatos", data: dadosProp, backgroundColor: LETRAS.map(l => CORES[l]) }] },
    options: { scales: { y: { beginAtZero: true, suggestedMax: 100, title: { display: true, text: "%" } } }, plugins: { legend: { display: false } } }
  });

  const prof = q.proficiencia || [];
  chartProf = new Chart($("grafico-proficiencia"), {
    type: "line",
    data: {
      labels: prof.map(p => Number(p.nota_media).toFixed(0)),
      datasets: LETRAS.map(l => ({
        label: l + (l === q.gabarito ? " (gabarito)" : ""),
        data: prof.map(p => ((p["p_" + l] ?? p[l]) || 0) * 100),
        borderColor: CORES[l],
        borderDash: l === q.gabarito ? [] : [6, 4],
        borderWidth: l === q.gabarito ? 3 : 1.5,
        pointRadius: 4,
        tension: 0.2
      }))
    },
    options: {
      scales: {
        x: { title: { display: true, text: "proficiência do aluno (nota média do bin)" } },
        y: { beginAtZero: true, suggestedMax: 100, title: { display: true, text: "probabilidade de marcar a alternativa (%)" } }
      }
    }
  });
}

function exportarSelecao() {
  const itens = questoes.filter(q => selecao.has(chave(q)));
  const texto = JSON.stringify({ total: itens.length, questoes: itens }, null, 2);
  const blob = new Blob([texto], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "selecao-enem.json";
  a.click();
  URL.revokeObjectURL(a.href);
}

async function copiarSelecao() {
  const itens = questoes.filter(q => selecao.has(chave(q)));
  const texto = JSON.stringify({ total: itens.length, questoes: itens }, null, 2);
  try {
    await navigator.clipboard.writeText(texto);
    $("copiar-selecao").textContent = "Copiado ✓";
  } catch {
    const ta = document.createElement("textarea");
    ta.value = texto;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    ta.remove();
    $("copiar-selecao").textContent = "Copiado ✓";
  }
  setTimeout(() => { $("copiar-selecao").textContent = "Copiar JSON"; }, 1500);
}

function debounce(fn, ms) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

function iniciarEventos() {
  $("filtro-ano").addEventListener("change", render);
  $("filtro-dificuldade").addEventListener("change", render);
  $("filtro-ordem").addEventListener("change", render);
  $("filtro-assunto").addEventListener("input", debounce(render, 150));
  $("filtro-busca").addEventListener("input", debounce(render, 150));
  $("limpar-filtros").addEventListener("click", () => {
    $("filtro-ano").value = "";
    $("filtro-dificuldade").value = "";
    $("filtro-assunto").value = "";
    $("filtro-busca").value = "";
    $("filtro-ordem").value = "padrao";
    document.querySelectorAll("#filtro-areas input").forEach(i => {
      i.checked = true;
      i.closest(".chip").classList.add("ativo");
    });
    render();
  });
  $("abrir-selecao").addEventListener("click", () => { $("painel-selecao").hidden = false; });
  $("fechar-selecao").addEventListener("click", () => { $("painel-selecao").hidden = true; });
  $("exportar-selecao").addEventListener("click", exportarSelecao);
  $("copiar-selecao").addEventListener("click", copiarSelecao);
  $("limpar-selecao").addEventListener("click", () => {
    selecao.clear();
    localStorage.setItem(LS_CHAVE, JSON.stringify([]));
    render();
    if (detalheAtual) atualizarBotaoDetalhe();
  });
  $("fechar-modal").addEventListener("click", fecharDetalhe);
  $("modal").addEventListener("click", ev => { if (ev.target === ev.currentTarget) fecharDetalhe(); });
  $("detalhe-selecionar").addEventListener("click", () => { if (detalheAtual) alternarSelecao(detalheAtual); });
  document.addEventListener("keydown", ev => {
    if (ev.key === "Escape") { fecharDetalhe(); $("painel-selecao").hidden = true; }
  });
}

async function init() {
  try { selecao = new Set(JSON.parse(localStorage.getItem(LS_CHAVE) || "[]")); } catch { selecao = new Set(); }
  iniciarEventos();
  try {
    await carregar();
  } catch (e) {
    $("contador-resultado").textContent = "Falha ao carregar os dados: " + e.message;
  }
}

init();
