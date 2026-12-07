const CORES = { A: "#e74c3c", B: "#2ecc71", C: "#3498db", D: "#f39c12", E: "#9b59b6" };
const LETRAS = ["A", "B", "C", "D", "E"];
let chartBarras = null, chartLinhas = null;

async function getJSON(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url + " → " + r.status);
  return r.json();
}

async function init() {
  const indice = await getJSON("../dados/questoes/indice.json");
  const selAno = document.getElementById("ano");
  Object.keys(indice).sort().forEach(a => selAno.add(new Option(a, a)));
  selAno.onchange = () => carregarAreas(indice);
  await carregarAreas(indice);
}

async function carregarAreas(indice) {
  const ano = document.getElementById("ano").value;
  const selArea = document.getElementById("area");
  selArea.innerHTML = "";
  Object.keys(indice[ano]).sort().forEach(a => selArea.add(new Option(a, a)));
  selArea.onchange = () => carregarQuestoes(indice);
  await carregarQuestoes(indice);
}

async function carregarQuestoes(indice) {
  const ano = document.getElementById("ano").value;
  const area = document.getElementById("area").value;
  const selQ = document.getElementById("questao");
  selQ.innerHTML = "";
  indice[ano][area].forEach(n => selQ.add(new Option("Q" + n, n)));
  selQ.onchange = () => carregarQuestao();
  await carregarQuestao();
}

async function carregarQuestao() {
  const ano = document.getElementById("ano").value;
  const area = document.getElementById("area").value;
  const n = document.getElementById("questao").value;
  const q = await getJSON(`../dados/questoes/${ano}/${area}/${n}.json`);

  document.getElementById("titulo-questao").textContent =
    `ENEM ${q.ano} · ${q.area} · Q${q.numero_na_prova}`;
  document.getElementById("texto-base").textContent = q.texto_base || "(texto base ainda não alimentado)";
  document.getElementById("comando").textContent = q.comando ? "Comando: " + q.comando : "";
  const ul = document.getElementById("alternativas");
  ul.innerHTML = "";
  LETRAS.forEach(l => {
    const li = document.createElement("li");
    li.textContent = `${l}) ${q.alternativas[l] || "—"}` + (l === q.gabarito ? "  ✓ gabarito" : "");
    if (l === q.gabarito) li.style.fontWeight = "bold";
    ul.appendChild(li);
  });
  document.getElementById("gabarito").textContent = q.gabarito || "—";
  const img = document.getElementById("imagem");
  if (q.imagem && q.imagem.url_publica) { img.src = q.imagem.url_publica; img.hidden = false; }
  else img.hidden = true;

  document.getElementById("tri-a").textContent = q.tri.a_discriminacao ?? "—";
  document.getElementById("tri-b").textContent = q.tri.b_dificuldade ?? "—";
  document.getElementById("tri-c").textContent = q.tri.c_chute ?? "—";
  document.getElementById("respondentes").textContent =
    `${q.total_respondentes} respondentes`;

  const labels = LETRAS;
  const dadosProp = LETRAS.map(l => (q.proporcao_alternativas[l] || 0) * 100);
  if (chartBarras) chartBarras.destroy();
  chartBarras = new Chart(document.getElementById("grafico-barras"), {
    type: "bar",
    data: { labels, datasets: [{ label: "% dos candidatos", data: dadosProp,
      backgroundColor: LETRAS.map(l => CORES[l]) }] },
    options: { scales: { y: { beginAtZero: true, title: { display: true, text: "%" } } },
               plugins: { legend: { display: false } } }
  });

  const prof = q.proficiencia || [];
  if (chartLinhas) chartLinhas.destroy();
  chartLinhas = new Chart(document.getElementById("grafico-linhas"), {
    type: "line",
    data: { labels: prof.map(p => p.nota_media.toFixed(0)),
      datasets: LETRAS.map(l => ({
        label: l + (l === q.gabarito ? " (gabarito)" : ""),
        data: prof.map(p => (p[l] || 0) * 100),
        borderColor: CORES[l],
        borderDash: l === q.gabarito ? [] : [6, 4],
        borderWidth: l === q.gabarito ? 3 : 1.5,
        pointRadius: 4, tension: 0.2
      })) },
    options: { scales: { x: { title: { display: true, text: "proficiência (nota média do bin)" } },
                          y: { beginAtZero: true, title: { display: true, text: "% no bin" } } } }
  });
}

init();
