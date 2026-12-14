// Confere o motor.js contra o Python: score, persona e decisão nos 14.753 assinantes; prompt numa amostra.
// Uso: node app/web/confere.js dados/3.ouro/app_web   (depois de app/exporta_web.py)
const fs = require("fs"), path = require("path");
const M = require("./motor.js");
const dir = process.argv[2] || "dados/3.ouro/app_web";
const ler = f => JSON.parse(fs.readFileSync(path.join(dir, f)));
const modelo = ler("modelo.json"), apoio = ler("apoio.json"), cl = ler("clientes.json");
const clientes = cl.linhas.map(l => Object.fromEntries(cl.colunas.map((k, i) => [k, l[i]])));
let dif = 0, persona = 0, decisao = 0;
for (const c of clientes) {
  const s = M.pontua(modelo, c);
  dif = Math.max(dif, Math.abs(s - c.score));
  if (c.treinos_12s > 0 && M.comPersona(modelo, c).persona !== c.persona) persona++;
  if (M.decide(c.segmento, c.plano, s, modelo.corte_cupom, c.braco_teste, c.fila_cs)[0] !== c.acao) decisao++;
}
const py = JSON.parse(fs.readFileSync(path.join(dir, "prompts_python.json")));
const prompts = Object.entries(py).filter(([u, p]) => M.montaPrompt(clientes.find(c => c.user_id === u), apoio) !== p).length;
console.log({ assinantes: clientes.length, dif_max_score: dif, persona_diferente: persona, decisao_diferente: decisao,
              prompts_conferidos: Object.keys(py).length, prompts_diferentes: prompts });
process.exit(dif < 1e-6 && !persona && !decisao && !prompts ? 0 : 1);
