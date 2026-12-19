/* Motor da versão HTML do app de retenção (AP10): a mesma conta de app/vitaliza.py e da regra de contato de
   notebooks/vitrine_app_ouro.py (AP4–AP9), em JavaScript. Roda no navegador e no node; app/web/confere.js compara
   com o Python: score, persona e decisão nos 14.753 assinantes, prompt e explicação numa amostra. */
(function (raiz) {
  const REGULARES = ["Regulares ao ar livre", "Regulares em ambiente fechado"];

  // Uma árvore: desce até a folha (variável -1) e devolve a fração que saiu nela (_floresta.preve_arvore)
  function arvore(t, x) {
    let no = 0;
    while (t.v[no] !== -1) no = x[t.v[no]] <= t.c[no] ? t.s[no] : t.n[no];
    return t.p[no];
  }

  // Score: média das 300 árvores (vitaliza.score)
  function pontua(modelo, c) {
    const x = modelo.variaveis.map(v => c[v]);
    let soma = 0;
    for (const t of modelo.arvores) soma += arvore(t, x);
    return soma / modelo.arvores.length;
  }

  // Persona, distâncias e marcas p_* (_base_modelo.Personas.aplica), para a simulação
  function comPersona(modelo, c) {
    const p = modelo.personas;
    const x = [Math.log1p(c.treinos_semana), Math.log1p(c.dias_sem_treino), Math.sqrt(c.tempo_casa_dias), c.pct_ar_livre]
      .map((v, i) => (v - p.media[i]) / p.desvio[i]);
    const dist = p.centros.map(ce => Math.sqrt(ce.reduce((s, v, i) => s + (x[i] - v) ** 2, 0)));
    const nome = c.treinos_semana > 0 ? p.nomes[dist.indexOf(Math.min(...dist))] : "Parados";
    const novo = { ...c, persona: nome };
    dist.forEach((d, i) => { novo["dist_" + (i + 1)] = d; });
    p.ordem.forEach((n, i) => { novo["p_" + i] = n === nome ? 1 : 0; });
    return novo;
  }

  // Regra de contato de vitrine_app_ouro.py (AP4, AP5, AP9), na mesma ordem: [ação, canal, oferta, motivo].
  // Quem passa do corte (os 10% de maior score, B10) entra no sorteio do cupom (B25: md5 ímpar = sorteio 0 recebe);
  // a vaga no CS e o sorteio vêm da base.
  function decide(c, score, corte) {
    const alvo = REGULARES.includes(c.segmento) && c.plano === "mensal";
    const ligada = alvo && c.renovacao === "ligada";
    if (ligada && score >= corte) return c.sorteio === 0
      ? ["contatar", "push + e-mail", "desafio + cupom 30% por 3 meses",
         "Regular mensal entre os 10% de maior score, sorteado para o cupom (B10, B25)"]
      : ["contatar", "push + e-mail", "desafio de 6 semanas",
         "Regular mensal entre os 10% de maior score, sorteado para o controle do cupom: só o desafio (B25)"];
    if (alvo && !ligada)
      return ["contatar", "push + e-mail", "desafio de 6 semanas",
              "Regular mensal com cobrança recusada (em carência): recebe o desafio, mas fica fora da ordem do cupom"];
    if (alvo)
      return ["contatar", "push + e-mail", "desafio de 6 semanas", "Regular mensal: o contato reduziu a saída na campanha de 10/08 (I1–I6)"];
    if (c.segmento === "Regulares ao ar livre" && c.plano === "anual")
      return ["contatar", "push + e-mail", "desafio de 6 semanas", "Regular ao ar livre no anual: o desafio reduziu a saída em 6,1 p.p. na campanha de 10/08 (AP16)"];
    if (c.segmento === "Parados") return ["não contatar", "—", "nenhuma", "Parados saíram mais quando contatados: +29,2 p.p. (B9)"];
    if (c.segmento === "Irregulares") return c.sorteio === 1
      ? ["testar", "push + e-mail", "plano de treino personalizado",
         "Teste dos Irregulares, braço de contato: o efeito na campanha de 10/08 não ficou claro (AP9)"]
      : ["testar", "— (controle)", "nenhuma",
         "Teste dos Irregulares, grupo de controle: sem contato, para medir o efeito do plano de treino (AP9)"];
    if (c.segmento === "Já desligou") return c.vaga_cs === 1
      ? ["contatar", "CS (ligação ou chat)", "pausa de 60 dias", "Renovação desligada e entre os 300 de maior score (teto do CS)"]
      : ["não contatar", "—", "nenhuma", "Renovação desligada fora dos 300 do CS: o contato não religou na campanha"];
    return ["não contatar", "—", "nenhuma", "Sem efeito claro do contato na campanha de 10/08 (Regulares em ambiente fechado no anual ou Veteranos): monitorar"];
  }

  // Quanto o score muda se cada variável voltar à mediana do segmento (vitaliza.explica): as n maiores
  function explica(modelo, c, medianas, n = 5) {
    const base = pontua(modelo, c);
    const out = modelo.variaveis.map((v, i) => ({
      v, nome: modelo.nomes[i], cliente: c[v], mediana: medianas[v],
      efeito: c[v] === medianas[v] ? 0 : 100 * (base - pontua(modelo, { ...c, [v]: medianas[v] })),
    }));
    return out.map((e, i) => [e, i]).sort((a, b) => Math.abs(b[0].efeito) - Math.abs(a[0].efeito) || a[1] - b[1])
      .slice(0, n).map(([e]) => e);
  }

  // round() do Python: o mais perto do valor exato do float; empate exato vai para o par (round(0.25, 1) = 0.2)
  function pyRound(x, casas = 0) {
    const f2 = 2 ** (casas + 1);
    if (Number.isInteger(x * f2)) {                       // só um float diádico pode cair num empate exato
      const y = x * 10 ** casas, b = Math.floor(y);
      if (y - b === 0.5) return (b % 2 === 0 ? b : b + 1) / 10 ** casas;
    }
    return Number(x.toFixed(casas));
  }

  // json.dumps(..., ensure_ascii=False, indent=2) do Python; floats sempre com ponto (3.0, não 3)
  class Float { constructor(x) { this.x = x; } }
  function pyDumps(o, nivel = 0) {
    const pad = "  ".repeat(nivel + 1), fim = "  ".repeat(nivel);
    if (o instanceof Float) { const s = String(o.x); return /[.e]/.test(s) || !isFinite(o.x) ? s : s + ".0"; }
    if (typeof o === "string" || typeof o === "number" || typeof o === "boolean" || o === null) return JSON.stringify(o);
    if (Array.isArray(o)) return o.length ? "[\n" + o.map(v => pad + pyDumps(v, nivel + 1)).join(",\n") + "\n" + fim + "]" : "[]";
    const ks = Object.keys(o);
    return ks.length ? "{\n" + ks.map(k => pad + JSON.stringify(k) + ": " + pyDumps(o[k], nivel + 1)).join(",\n") + "\n" + fim + "}" : "{}";
  }

  const faixa = s => (s >= 0.20 ? "alto" : s >= 0.10 ? "médio" : "baixo");   // vitaliza.faixa

  // vitaliza.contexto: segmento, score, variáveis do cliente e a decisão de contato
  function contexto(c, apoio) {
    const assinante = {};
    for (const [v, rot] of Object.entries(apoio.rotulos))
      assinante[rot] = v === "treinos_semana" || v === "km_treino" ? new Float(pyRound(c[v], 1)) : pyRound(c[v]);
    return {
      segmento: c.segmento, descricao_segmento: apoio.personas[c.segmento],
      score_60d: new Float(pyRound(c.score, 3)), faixa_de_risco: faixa(c.score),
      plano: c.plano, canal_de_contato: c.canal_contato, oferta: c.oferta,
      condicoes_da_oferta: apoio.ofertas[c.oferta] || "",
      motivo_da_acao: c.motivo.replace(/\s*\([A-Z]+\d+[^)]*\)/g, ""),     // sem os IDs do decisoes.md
      assinante,
    };
  }

  // vitaliza.prompt
  const montaPrompt = (c, apoio) =>
    "Escreva a mensagem de retenção para este assinante. Dados do sistema de retenção:\n\n" + pyDumps(contexto(c, apoio));

  // vitaliza.revisa: checagens do briefing antes do envio; um alerta pede revisão humana
  function revisa(t, c, apoio) {
    const corpo = Object.entries(t).filter(([k]) => k !== "dados_usados").map(([, v]) => String(v)).join(" ").toLowerCase();
    const al = Object.entries(apoio.proibidas).filter(([, rx]) => new RegExp(rx).test(corpo)).map(([n]) => "menciona " + n);
    // AP14: "sem desconto" (que o modelo copia da oferta) e "100% grátis" não são desconto
    const semNegacao = corpo.replace(/(^|[^\p{L}\p{N}_])(sem|nenhum)\s+desconto/gu, "$1");
    if (!c.oferta.includes("cupom") && /desconto|\d+\s*%\s*(off|de\s+desc|mais\s+barat|a\s+menos)/.test(semNegacao))
      al.push("fala de desconto sem cupom na oferta");
    for (const [k, n] of [["push_titulo", 40], ["push_texto", 120], ["email_assunto", 60]])
      if ((t[k] || "").length > n) al.push(`${k} passa de ${n} caracteres`);
    const palavras = (t.email_corpo || "").split(/\s+/).filter(Boolean).length;
    if (palavras < 40 || palavras > 140) al.push(`e-mail com ${palavras} palavras`);
    if (c.oferta.includes("cupom") && !corpo.includes("30")) al.push("a oferta tem cupom e o texto não cita os 30%");
    const roteiro = (t.roteiro_cs || "").trim(), nr = roteiro.split(/\s+/).filter(Boolean).length;
    if (c.canal_contato.startsWith("CS")) {
      if (!roteiro) al.push("canal CS sem roteiro para o atendente");
      else if (nr > 90) al.push(`roteiro do CS com ${nr} palavras`);
    } else if (roteiro) al.push("roteiro do CS em contato que não é por CS");
    return al;
  }

  const br = (x, casas = 0) => x.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });

  const api = { pontua, comPersona, decide, explica, faixa, contexto, montaPrompt, revisa, pyRound, br, REGULARES };
  if (typeof module !== "undefined") module.exports = api; else raiz.Motor = api;
})(typeof window !== "undefined" ? window : globalThis);
