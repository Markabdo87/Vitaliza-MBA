/* Motor da versão HTML do app: a mesma conta de app/motor.py e notebooks/_plano.py, em JavaScript.
   Roda no navegador e no node (conferência: app/web/confere.js compara com o Python nos 14.753 assinantes). */
(function (raiz) {
  const REGULARES = ["Regulares ao ar livre", "Regulares em ambiente fechado"];
  const PERSONAS = ["Parados", "Irregulares", "Regulares ao ar livre", "Regulares em ambiente fechado", "Veteranos"];
  const CUSTO = { email: 0.01, cs: 18.0, cupom_mensal: 35.91 };
  const TETO_CS = 300;

  // Uma árvore: desce até a folha (variável -1) e devolve a fração que saiu nela (_floresta.preve_arvore)
  function arvore(t, x) {
    let no = 0;
    while (t.v[no] !== -1) no = x[t.v[no]] <= t.c[no] ? t.s[no] : t.n[no];
    return t.p[no];
  }

  // Score: média das 300 árvores (Floresta.preve)
  function pontua(modelo, c) {
    const x = modelo.variaveis.map(v => c[v]);
    let soma = 0;
    for (const t of modelo.arvores) soma += arvore(t, x);
    return soma / modelo.arvores.length;
  }

  // Persona e distâncias aos centros (_base_modelo.Personas.aplica)
  function comPersona(modelo, c) {
    const p = modelo.personas;
    const x = [Math.log1p(c.treinos_semana), Math.log1p(c.dias_sem_treino), Math.sqrt(c.tempo_casa_dias), c.pct_ar_livre]
      .map((v, i) => (v - p.media[i]) / p.desvio[i]);
    const dist = p.centros.map(ce => Math.sqrt(ce.reduce((s, v, i) => s + (x[i] - v) ** 2, 0)));
    const nome = c.treinos_semana > 0 ? p.nomes[dist.indexOf(Math.min(...dist))] : "Parados";
    const novo = { ...c, persona: nome };
    dist.forEach((d, i) => { novo["dist_" + (i + 1)] = d; });
    PERSONAS.forEach((n, i) => { novo["p_" + i] = n === nome ? 1 : 0; });
    return novo;
  }

  // Regra de contato (notebooks/_plano.py, AP3)
  function decide(seg, plano, score, corte, braco, fila) {
    if (seg === "Parados") return ["não contatar", "", "", 0, 0];
    if (REGULARES.includes(seg) && plano === "mensal") {
      if (score >= corte) return ["desafio + cupom", "push + e-mail", "desafio de 6 semanas + 30% de desconto por 3 meses",
        CUSTO.email + CUSTO.cupom_mensal, 1];
      return ["desafio", "push + e-mail", "desafio de 6 semanas", CUSTO.email, 1];
    }
    if (REGULARES.includes(seg) || seg === "Veteranos") return ["monitorar", "", "", 0, 0];
    if (seg === "Irregulares") return braco === "contato"
      ? ["teste: plano personalizado", "push + e-mail", "plano de treino personalizado", CUSTO.email, 1]
      : ["teste: controle", "", "", 0, 0];
    if (fila > 0 && fila <= TETO_CS) return ["CS: pausa", "CS", "pausa da assinatura por até 60 dias", CUSTO.cs, 0];
    return ["fila do CS", "", "", 0, 0];
  }

  // Quanto o score muda ao trocar cada variável pela mediana da persona (motor.explica)
  function explica(modelo, c, medianas, nomes) {
    const base = pontua(modelo, c);
    const out = [];
    for (const [v, nome] of Object.entries(nomes)) {
      if (v in medianas && c[v] !== medianas[v]) {
        const s = pontua(modelo, { ...c, [v]: medianas[v] });
        out.push({ v, nome, cliente: c[v], mediana: medianas[v], efeito: 100 * (base - s) });
      }
    }
    return out.sort((a, b) => Math.abs(b.efeito) - Math.abs(a.efeito));
  }

  // Arredondamento do Python (round): empate exato vai para o par (3,25 -> 3,2)
  function arred(x, casas = 0) {
    const f = 10 ** casas, y = x * f, b = Math.floor(y);
    return (y - b === 0.5 ? (b % 2 === 0 ? b : b + 1) : Math.round(y)) / f;
  }

  const faixa = s => (s >= 0.25 ? "alto" : s >= 0.10 ? "médio" : "baixo");

  // Pedido à IA (motor.monta_prompt): só as variáveis do briefing, nada de saúde (B7)
  function montaPrompt(c, apoio) {
    const meses = c.tempo_casa_dias / 30.4;
    const dados = [
      ["segmento", c.segmento], ["perfil do segmento", apoio.angulo[c.segmento] || ""],
      ["risco de sair em 60 dias (não citar)", `${faixa(c.score)} (score ${c.score.toFixed(2)})`],
      ["plano", c.plano], ["treinos por semana nas últimas 12 semanas", arred(c.treinos_semana, 1).toFixed(1)],
      ["dias desde o último treino", Math.trunc(c.dias_sem_treino)],
      ["tempo de assinatura", meses >= 1 ? `${arred(meses)} meses` : `${Math.trunc(c.tempo_casa_dias)} dias`],
      ["% dos treinos ao ar livre", arred(c.pct_ar_livre)],
      ["dias até a próxima renovação", Math.trunc(c.dias_ate_renovar)],
      ["oferta (use exatamente esta)", apoio.oferta_texto[c.oferta] || c.oferta], ["canal", c.canal_contato]];
    return "Escreva o push e o e-mail para este assinante.\n\n" + dados.map(([k, v]) => `- ${k}: ${v}`).join("\n");
  }

  // Conferência do texto contra o briefing (motor.confere_texto)
  const PROIBIDO = {
    "saúde ou corpo (B7)": /sa[úu]de|doen|\bpeso\b|emagre|\bcorpo\b|\bdor\b|\bdores\b|les[ãa]o|diabet|colesterol/,
    "promessa de resultado": /garant|resultado certo|vai perder|vai ganhar|transforma/,
    "cita risco, saída ou cancelamento": /cancel|risco|score|sair da vitaliza|desligou|renova[çc][ãa]o desligada/,
  };
  const LIMITES = { push_titulo: 40, push_texto: 120, email_assunto: 60, email_corpo: 600 };
  function confereTexto(t, oferta) {
    const al = [], tudo = Object.values(t).join(" ").toLowerCase();
    for (const [regra, re] of Object.entries(PROIBIDO)) { const m = tudo.match(re); if (m) al.push(`${regra}: "${m[0]}"`); }
    for (const [k, lim] of Object.entries(LIMITES)) if ((t[k] || "").length > lim) al.push(`${k} com ${t[k].length} caracteres (limite ${lim})`);
    const cupom = oferta.includes("30%");
    if (/\d+\s*%/.test(tudo) && !cupom) al.push("cita desconto, mas a oferta deste cliente não tem cupom");
    if (cupom && !tudo.includes("30%")) al.push("a oferta tem 30% de desconto, mas o texto não cita");
    return al;
  }

  const br = (x, casas = 0) => x.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });

  const api = { pontua, comPersona, decide, explica, faixa, montaPrompt, confereTexto, br, PERSONAS, REGULARES };
  if (typeof module !== "undefined") module.exports = api; else raiz.Motor = api;
})(typeof window !== "undefined" ? window : globalThis);
