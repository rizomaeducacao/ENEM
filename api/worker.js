// Cloudflare Worker — API pública das questões do ENEM.
// Serve os JSONs hospedados no próprio repositório GitHub (raw), com CORS aberto.
//
// Endpoints:
//   GET /                 → lista de anos
//   GET /indice           → índice completo (ano → área → questões)
//   GET /questao?ano=2023&area=CH&n=80  → JSON da questão
//   GET /questoes?ano=2023&area=CH      → lista de todas as questões da área
//
// Deploy: Cloudflare Dashboard → Workers → create, cola este código.
// Variável de ambiente (opcional): REPO = "rizomaeducacao/ENEM" e BRANCH = "main"

const REPO = "rizomaeducacao/ENEM";
const BRANCH = "main";
const RAW = `https://raw.githubusercontent.com/${REPO}/${BRANCH}/dados/questoes`;

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
  "Content-Type": "application/json; charset=utf-8",
};

async function proxy(path) {
  const r = await fetch(`${RAW}/${path}`);
  return new Response(r.body, { status: r.status, headers: CORS });
}

export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") return new Response(null, { headers: CORS });

    if (url.pathname === "/" || url.pathname === "/indice") {
      return proxy("indice.json");
    }
    if (url.pathname === "/questao") {
      const ano = url.searchParams.get("ano");
      const area = url.searchParams.get("area");
      const n = url.searchParams.get("n");
      if (!ano || !area || !n) {
        return new Response(JSON.stringify({ erro: "use ?ano=2023&area=CH&n=80" }), { status: 400, headers: CORS });
      }
      return proxy(`${ano}/${area}/${n}.json`);
    }
    if (url.pathname === "/questoes") {
      const ano = url.searchParams.get("ano");
      const area = url.searchParams.get("area");
      if (!ano || !area) {
        return new Response(JSON.stringify({ erro: "use ?ano=2023&area=CH" }), { status: 400, headers: CORS });
      }
      const indice = await (await fetch(`${RAW}/indice.json`)).json();
      const nums = (indice[ano] && indice[ano][area]) || [];
      const questoes = await Promise.all(nums.map(n =>
        fetch(`${RAW}/${ano}/${area}/${n}.json`).then(r => r.json())));
      return new Response(JSON.stringify({ ano, area, total: questoes.length, questoes }),
                          { headers: CORS });
    }
    return new Response(JSON.stringify({ erro: "rota não encontrada" }), { status: 404, headers: CORS });
  },
};
