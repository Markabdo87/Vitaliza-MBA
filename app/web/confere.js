// Confere o motor.js contra o Python (AP10): score, persona e decisão nos 14.753 assinantes; prompt e explicação
// do score numa amostra (python.json, feito por app/exporta_web.py com app/vitaliza.py).
// Uso: node app/web/confere.js [dados/3.ouro/app_web]     Sai com código 1 se algo diferir.
const fs = require("fs"), path = require("path");
const M = require("./motor.js");
const dir = process.argv[2] || "dados/3.ouro/app_web";
const ler = f => JSON.parse(fs.readFileSync(path.join(dir, f)));
const modelo = ler("modelo.json"), apoio = ler("apoio.json"), cl = ler("clientes.json"), py = ler("python.json");
const clientes = cl.linhas.map(l => Object.fromEntries(cl.colunas.map((k, i) => [k, l[i]])));
const porId = new Map(clientes.map(c => [c.user_id, c]));

let dif = 0, persona = 0, decisao = 0, distancia = 0;
const exemplosDecisao = [];
for (const c of clientes) {
  const s = M.pontua(modelo, c);
  dif = Math.max(dif, Math.abs(s - c.score));
  const p = M.comPersona(modelo, c);                 // persona refeita das quatro variáveis = a gravada no modelo
  if (p.persona !== c.persona) persona++;
  for (let i = 1; i <= 4; i++) distancia = Math.max(distancia, Math.abs(p["dist_" + i] - c["dist_" + i]));
  const d = M.decide(c, c.score, modelo.corte_cupom);
  if (d.join("|") !== [c.acao, c.canal_contato, c.oferta, c.motivo].join("|")) {
    decisao++;
    if (exemplosDecisao.length < 3) exemplosDecisao.push({ user_id: c.user_id, js: d, py: [c.acao, c.canal_contato, c.oferta, c.motivo] });
  }
}

let prompts = 0, explicacoes = 0;
const exemplosPrompt = [];
for (const [u, ref] of Object.entries(py)) {
  const c = porId.get(u);
  const p = M.montaPrompt(c, apoio);
  if (p !== ref.prompt) { prompts++; if (exemplosPrompt.length < 1) exemplosPrompt.push({ u, js: p, py: ref.prompt }); }
  const ex = M.explica(modelo, c, apoio.medianas[c.segmento]);
  // mesmos tamanhos de efeito, na mesma ordem; cada variável com o mesmo efeito no Python, salvo empate de tamanho
  // (até 1e-12, a ordem da soma das árvores muda a 16ª casa e decide quem fica na frente ou no 5º lugar)
  // Por isso: cada variável do Python tem o mesmo efeito no JavaScript (procurada nas 10 maiores), e os tamanhos
  // das 5 maiores batem na ordem.
  const ex10 = M.explica(modelo, c, apoio.medianas[c.segmento], 10);
  const ok = ex.length === ref.explica.length
    && ex.every((e, i) => Math.abs(Math.abs(e.efeito) - Math.abs(ref.explica[i][1])) < 1e-9)
    && ref.explica.every(([n, v]) => Math.abs(v) < 1e-12 || ex10.some(e => e.nome === n && Math.abs(e.efeito - v) < 1e-9));
  if (!ok) explicacoes++;
}

const r = { assinantes: clientes.length, dif_max_score: dif, persona_diferente: persona, dif_max_distancia: distancia,
            decisao_diferente: decisao, prompts_conferidos: Object.keys(py).length, prompts_diferentes: prompts,
            explicacoes_diferentes: explicacoes };
console.log(r);
if (exemplosDecisao.length) console.log("decisões diferentes (exemplos):", exemplosDecisao);
if (exemplosPrompt.length) console.log("prompt diferente:\n--- js\n" + exemplosPrompt[0].js + "\n--- python\n" + exemplosPrompt[0].py);
process.exit(dif < 1e-9 && !persona && distancia < 1e-9 && !decisao && !prompts && !explicacoes ? 0 : 1);
