"""Ouro + prata -> artefatos/analises/artefato_1_corrigido.html (Customer Segmentation Report, versão corrigida).

O Artefato 1 original (`artefatos/analises/customer_segmentation_report.html`) fica como está, para comparação.
Esta versão usa só as personas Y (segmentos_personas.csv) e a campanha por persona (uplift_personas.csv).

Regras (decisões D1–D4 no decisoes.md):
  1. Ordem do texto: quem são os assinantes, as personas, como os grupos se formam e só então a saída.
  2. Retrato em 30/09/2026 (todos os pagantes ativos); taxa de saída e campanha na base de 31/07/2026.
  3. Objetivo declarado: `objetivo_texto` com conteúdo, classificado por palavras na ordem de TEMAS (vale o
     primeiro que casar). "Evento com data" vem antes: "perder peso até o verão" tem prazo.
  4. Cotovelo e silhueta de k = 1 a 8 com a transformação escolhida em Y3, para mostrar por que são 4 grupos
     do k-means mais os Parados.
Nenhum número fica fixo no texto; as conclusões têm guarda e o notebook para se uma deixar de valer.

Uso: .venv/bin/python notebooks/artefato_1_corrigido.py   (depois do laço do ouro)
"""
import re
import sys

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from _metricas_segmentacao import agrupa, silhueta
from _ouro import OURO, RAIZ, ler_prata

MOLDE = RAIZ / "estudos-analises" / "customer_segmentation_report.template.html"   # só o estilo e o logo
SAIDA = RAIZ / "artefatos" / "analises" / "artefato_1_corrigido.html"
PA, IRR, AR, FE, VE = ORDEM = ["Parados", "Irregulares", "Regulares ao ar livre", "Regulares em ambiente fechado",
                               "Veteranos"]
TEMAS = [
    ("Evento com data", r"preciso estar pront|prova|maratona|marathon|casamento|wedding|formatura|viage|f[eé]rias|anivers|"
                        r"ver[aã]o|granfondo|festa|evento|conven[cç][aã]o"),
    ("Desempenho no esporte", r"pace|pedal|planilha|10k|corrida|correr mais|r[aá]pido|faster"),
    ("Companhia", r"companhia|pessoal|galera|grupo|namorad|amig|junto|friend"),
    ("Peso e forma", r"perder|emagre|barriga|corpo|forma|lose|get fit|secar"),
    ("Pausa para a cabeça", r"s[oó] meu|desligar|celular|ansiedade|mental|cabe[cç]a|dormir"),
    ("Saúde", r"sa[uú]de|m[eé]dic|press[aã]o|colesterol|\bdor\b|costas|disposi|healthy|feel better|sedent"),
]
NOME_TIPO = {"corrida": "corrida", "caminhada": "caminhada", "pedal": "pedal", "forca": "força",
             "funcional": "funcional", "yoga": "yoga"}


def br(x, d=1):
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".").replace("-", "−")


def pp(x):
    return ("+" if x > 0 else "") + br(x) + " p.p."


def exige(cond, frase):
    if not cond:
        sys.exit(f"a conclusão deixou de valer: {frase}. Revise o texto antes de publicar.")


def ouro(nome):
    if not (OURO / nome).exists():
        sys.exit(f"falta dados/3.ouro/{nome}: rode o laço do ouro antes")
    return pd.read_csv(OURO / nome)


# --- 1. números -----------------------------------------------------------------------------------
s, u = ouro("segmentos_personas.csv"), ouro("uplift_personas.csv")
h = s[s.data_ref == "2026-09-30"].copy()
j = s[(s.data_ref == "2026-07-31") & (s.segmento != "Já desligou")].copy()
n = h.segmento.value_counts()
onb = ler_prata("onboarding.csv", ["user_id", "objetivo_texto", "flag_objetivo_sem_conteudo", "dias_por_semana"])
h = h.merge(onb, on="user_id", how="left", validate="one_to_one")
util = h[(h.flag_objetivo_sem_conteudo == 0) & h.objetivo_texto.notna()].copy()
util["tema"] = [next((nome for nome, r in TEMAS if re.search(r, t.lower())), "Outro") for t in util.objetivo_texto]
tema = 100 * util.tema.value_counts(normalize=True)
tp = 100 * pd.crosstab(util.segmento, util.tema, normalize="index")
exige(tema.get("Outro", 0) < 5, "a regra de temas classifica quase todos os objetivos")
at = pd.read_parquet(RAIZ / "dados/2.prata/atividades.parquet", columns=["user_id", "inicio_brt", "tipo"])
at = at[(at.inicio_brt >= "2026-07-09") & (at.inicio_brt < "2026-10-01")].merge(h[["user_id", "segmento"]], on="user_id")
tipo = 100 * at.tipo.value_counts(normalize=True)
tipo_p = 100 * pd.crosstab(at.segmento, at.tipo, normalize="index")
g = h.groupby("segmento")
med = g[["treinos_semana", "dias_sem_treino", "tempo_casa_dias", "pct_ar_livre", "dias_por_semana"]].median()
media_t, plan = g.treinos_semana.mean(), g.dias_por_semana.mean()
anual = 100 * g.plano.apply(lambda x: (x == "anual").mean())
saida, media = 100 * j.groupby("segmento").saiu_60d.mean(), 100 * j.saiu_60d.mean()
ef = u[u.quadro == "persona"].set_index("persona")
ep = u[u.quadro == "persona × plano"].set_index(["persona", "plano"])
ad = u[(u.quadro == "persona × plano × oferta") & (u.persona == AR) & (u.plano == "anual") & (u.oferta == "desafio")].iloc[0]
recusa = int(h.recusa_180d.sum())
reg_mensal = int((h.segmento.isin([AR, FE]) & (h.plano == "mensal")).sum())

a = j[j.treinos_12s > 0]
X = StandardScaler().fit_transform(pd.DataFrame({
    "t": np.log1p(a.treinos_semana), "d": np.log1p(a.dias_sem_treino), "c": np.sqrt(a.tempo_casa_dias), "p": a.pct_ar_livre}))
ks = range(1, 9)
kms = {k: agrupa(X, k) for k in ks}
iner = pd.Series({k: kms[k].inertia_ for k in ks}) / kms[1].inertia_ * 100
sil = pd.Series({k: silhueta(X, kms[k].labels_) for k in ks if k > 1})
corda = 1 - (iner.index.to_series() - 1) / 7 - (iner - iner.min()) / (iner.max() - iner.min())
print(pd.DataFrame({"inércia %": iner, "silhueta": sil, "distância à corda": corda}).round(3).to_string())
print(tema.round(1).to_string(), "\n", tp.round(1).to_string(), "\n", tipo_p.round(0).to_string())

exige(sil.idxmax() == 4 and corda.idxmax() == 4, "cotovelo e silhueta apontam quatro grupos")
exige(ef.loc[PA, "leitura"] == "firme" and ef.loc[PA, "efeito_pp"] > 0, "Parados saem mais quando contatados")
exige(all(ep.loc[(x, "mensal"), "leitura"] == "firme" and ep.loc[(x, "mensal"), "efeito_pp"] < 0 for x in (AR, FE)),
      "o contato reduz a saída dos Regulares mensais")
exige(ad.leitura == "firme" and ad.efeito_pp < 0, "o desafio reduz a saída dos Regulares ao ar livre no anual")
exige(ef.loc[IRR, "leitura"] == "sem efeito claro", "Irregulares sem efeito claro")
exige(tema.drop("Outro").idxmax() in ("Saúde", "Evento com data"), "saúde e evento com data lideram os objetivos")
exige(tp.loc[FE, "Pausa para a cabeça"] == tp.loc[ORDEM, "Pausa para a cabeça"].max(), "pausa é marca do ambiente fechado")
exige(tp.loc[PA, "Evento com data"] == tp.loc[ORDEM, "Evento com data"].max(), "evento com data pesa mais nos Parados")

# --- 2. blocos -------------------------------------------------------------------------------------


def barras(itens, escala, cor=""):
    return "".join(f'<div class="bar-row"><div class="bar-label">{r}</div><div class="bar-track"><div class="bar-fill {c or cor}" '
                   f'style="width:{100 * v / escala:.1f}%"></div></div><div class="bar-value">{br(v, d)}%</div></div>'
                   for r, v, c, d in itens)


def curva(serie, titulo, fmt):
    """Linha simples em SVG, com k = 4 em destaque."""
    W, H, E, D, T, B = 480, 230, 24, 24, 34, 34
    lo, hi = serie.min(), serie.max()
    x = lambda k: E + (k - 1) / 7 * (W - E - D)
    y = lambda v: T + (hi - v) / (hi - lo) * (H - T - B)
    pts = " ".join(f"{x(k):.1f},{y(v):.1f}" for k, v in serie.items())
    marc = "".join(f'<circle cx="{x(k):.1f}" cy="{y(v):.1f}" r="{6 if k == 4 else 4}" fill="{"#ff4545" if k == 4 else "#066d73"}"/>'
                   f'<text x="{x(k):.1f}" y="{y(v) - 11:.1f}" text-anchor="middle" font-size="12" '
                   f'font-weight="{700 if k == 4 else 300}">{fmt(v)}</text>'
                   f'<text x="{x(k):.1f}" y="{H - 8}" text-anchor="middle" font-size="12">{k}</text>' for k, v in serie.items())
    return (f'<div class="chart-card"><p class="chart-title">{titulo}</p><svg viewBox="0 0 {W} {H}" width="100%" role="img" '
            f'aria-label="{titulo}" fill="#2e2640"><polyline points="{pts}" fill="none" stroke="#066d73" stroke-width="2"/>{marc}</svg></div>')


def tipos(sg, q=3):
    t = tipo_p.loc[sg].nlargest(q)
    return ", ".join(f"{NOME_TIPO[k]} ({br(v, 0)}%)" for k, v in t.items())


def cartao(sg, quem, busca, hip):
    linhas = [("Quem é", quem), ("O que busca", busca), ("Hipótese de saída", hip)]
    corpo = "".join(f"<div><dt>{r}</dt><dd>{t}</dd></div>" for r, t in linhas)
    return (f'<article class="persona-card"><div class="persona-heading"><h3>{sg}</h3></div>'
            f'<div class="persona-stats"><span><b>{br(n[sg], 0)}</b>assinantes</span><span><b>{br(anual[sg], 0)}%</b>'
            f'no anual</span><span><b>{br(media_t[sg])}</b>treinos por semana</span></div><dl class="field-list">{corpo}</dl></article>')


def obj(sg, t):
    return f"{br(tp.loc[sg, t], 0)}%"


def rotina(sg):
    d = med.loc[sg, "dias_sem_treino"]
    return (f"Treinou pela última vez há {br(d, 0)} {'dia' if d < 1.5 else 'dias'} e tem {br(med.loc[sg, 'tempo_casa_dias'] / 30.4375, 0)} "
            f"meses de casa (medianas).")


cartoes = "".join([
    cartao(AR, f"Corre, pedala ou caminha: {tipos(AR)}. {rotina(AR)}",
           f"{obj(AR, 'Evento com data')} têm um evento com data e {obj(AR, 'Desempenho no esporte')} querem render mais no esporte.",
           "O objetivo com data é cumprido e falta o próximo."),
    cartao(FE, f"Treina em ambiente fechado: {tipos(FE)}. {rotina(FE)}",
           f"{obj(FE, 'Pausa para a cabeça')} procuram uma pausa para a cabeça, a maior fatia entre as personas. "
           f"{obj(FE, 'Saúde')} falam de saúde.", "No mensal, a rotina ainda é recente e o reajuste pesa a cada cobrança."),
    cartao(IRR, f"Planejou {br(plan[IRR])} dias por semana e faz {br(media_t[IRR])} treinos (médias). {rotina(IRR)}",
           f"{obj(IRR, 'Saúde')} falam de saúde e {obj(IRR, 'Companhia')} querem companhia, a maior fatia entre as personas.",
           "O hábito não se firmou: a pessoa continua, mas sem regularidade."),
    cartao(PA, f"Não treina há pelo menos 12 semanas: {br(med.loc[PA, 'dias_sem_treino'], 0)} dias sem treino registrado "
           f"e {br(med.loc[PA, 'tempo_casa_dias'] / 30.4375, 0)} meses de casa (medianas).",
           f"{obj(PA, 'Evento com data')} tinham um evento com data, a maior fatia entre as personas.",
           "O evento passou e o anual segue pago. O contato pode lembrar a pessoa de cancelar."),
    cartao(VE, f"Está há {br(med.loc[VE, 'tempo_casa_dias'] / 365.25)} anos na Vitaliza (mediana). Treina de tudo: {tipos(VE)}.",
           f"{obj(VE, 'Saúde')} falam de saúde e {obj(VE, 'Pausa para a cabeça')} de uma pausa para a cabeça.",
           "Hábito formado. Parte é sobrevivência: quem não gostou já saiu."),
])
exige(tp.loc[IRR, "Companhia"] == tp.loc[ORDEM, "Companhia"].max(), "companhia é marca dos Irregulares")
linhas_ef = "".join(
    f'<tr><td><b>{sg}</b></td><td class="num">{br(saida[sg])}%</td><td class="num">{br(ef.loc[sg, "taxa_controle"])}%</td>'
    f'<td class="num">{br(ef.loc[sg, "taxa_contatados"])}%</td><td class="num"><b>{pp(ef.loc[sg, "efeito_pp"])}</b></td>'
    f'<td>{ef.loc[sg, "leitura"]}</td></tr>' for sg in ORDEM)
molde = MOLDE.read_text(encoding="utf-8")
estilo = re.search(r"<style>.*?</style>", molde, re.S).group(0)
logo = re.search(r'<img class="logo".*?>', molde, re.S).group(0)
lid = tema.drop("Outro").sort_values(ascending=False)

# --- 3. página ----------------------------------------------------------------------------------------
html = f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Customer Segmentation Report (corrigido) | Vitaliza</title>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@300;600;700&family=Platypi:wght@700&display=swap" rel="stylesheet">
{estilo}
<style>a {{ color: var(--verde-escuro); text-decoration: underline; }} .duas {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
.duas > * {{ min-width: 0; }} .bar-row {{ grid-template-columns: minmax(130px, 190px) minmax(60px, 1fr) 62px; }}
@media (max-width: 760px) {{ .duas {{ grid-template-columns: 1fr; }} }}</style></head>
<body><main><div class="page-inner">
<header class="masthead"><div class="masthead-copy"><p class="eyebrow">Case Vitaliza · Grupo 07 · Módulo 2</p>
<h1>Customer Segmentation Report</h1><p class="subtitle">Quem são os assinantes da Vitaliza e o que fazer com cada grupo.</p></div>{logo}</header>

<section id="resumo"><p class="section-kicker">01 · Resumo</p><h2>Agir nos Regulares mensais e não contatar os Parados</h2>
<p>A Vitaliza tem {br(len(h), 0)} assinantes pagantes em 30/09/2026. O que os distingue é a rotina de treino, não o cadastro.
Eles formam cinco personas, e cada uma respondeu de um jeito à campanha de agosto.</p>
<div class="callout"><p><b>Recomendação.</b> Concentrar o contato nos {br(reg_mensal, 0)} Regulares do plano mensal. Na campanha, o contato
reduziu a saída deles: {pp(ep.loc[(AR, 'mensal'), 'efeito_pp'])} ao ar livre e {pp(ep.loc[(FE, 'mensal'), 'efeito_pp'])} em ambiente fechado.</p>
<p>Não contatar os {br(n[PA], 0)} Parados. Com contato, {br(ef.loc[PA, 'taxa_contatados'])}% decidiram sair; sem contato,
{br(ef.loc[PA, 'taxa_controle'])}%.</p></div></section>

<section id="assinantes"><p class="section-kicker">02 · Quem são os assinantes</p><h2>Treinam pela saúde ou para um dia marcado</h2>
<div class="kpi-grid"><div class="kpi"><b>{br(100 * (h.plano == 'mensal').mean(), 0)}%</b><span>no plano mensal</span></div>
<div class="kpi"><b>{br(h.tempo_casa_dias.median() / 30.4375, 0)} meses</b><span>de casa (mediana)</span></div>
<div class="kpi"><b>{br(h.treinos_semana.median())}</b><span>treinos por semana (mediana)</span></div>
<div class="kpi"><b>{br(100 * (h.treinos_12s == 0).mean(), 0)}%</b><span>sem nenhum treino em 12 semanas</span></div></div>
<div class="duas"><div class="chart-card"><p class="chart-title">O que disseram buscar</p>
{barras([(k, v, '', 0) for k, v in lid.items()], lid.max())}</div>
<div class="chart-card"><p class="chart-title">O que treinam</p>
{barras([(NOME_TIPO[k].capitalize(), v, '', 0) for k, v in tipo.items()], tipo.max())}</div></div>
<p class="source-note">Objetivo: {br(len(util), 0)} assinantes que escreveram um objetivo com conteúdo no cadastro
({br(100 * len(util) / len(h), 0)}% da base), classificados por palavras; {br(tema.get('Outro', 0), 0)}% ficaram sem tema.
Treinos: 09/07 a 30/09/2026.</p></section>

<section id="personas"><p class="section-kicker">03 · Personas</p><h2>Cinco rotinas diferentes</h2>
<div class="persona-grid">{cartoes}</div>
<h3 style="margin-top:30px">Duas regras operacionais, que não são personas</h3>
<p>Persona descreve a rotina. Estas listas dependem só do estado da assinatura e têm ação própria.</p>
<div class="table-wrap"><table><tr><th>Lista</th><th>Regra</th><th class="num">Assinantes</th><th>O que fazer</th></tr>
<tr><td><b>Já desligou a renovação</b></td><td>Renovação automática desligada. Fica fora das personas</td><td class="num">{br(n['Já desligou'], 0)}</td>
<td>A decisão foi tomada. O contato de agosto não fez mais gente religar</td></tr>
<tr><td><b>Cobrança recusada</b></td><td>Alguma recusa em 180 dias. Pode estar em qualquer persona</td><td class="num">{br(recusa, 0)}</td>
<td>Corrigir a cobrança, sem oferta</td></tr></table></div>
<p class="source-note">Retrato de 30/09/2026. Os treinos por semana são médias. As hipóteses de saída são leituras do grupo, ainda não testadas.</p></section>

<section id="metodo"><p class="section-kicker">04 · Como os grupos se formam</p><h2>Cotovelo e silhueta apontam quatro grupos, mais os Parados</h2>
<p>Quem não treinou em 12 semanas é Parado por regra: sem treino, não há frequência nem local para comparar. Os demais passam por um
k-means com quatro variáveis, todas normalizadas antes de agrupar.</p>
<div class="table-wrap"><table><tr><th>Variável</th><th>Tratamento</th><th>Motivo</th></tr>
<tr><td>Treinos por semana</td><td>log + padronização</td><td>Poucas pessoas treinam muito e puxariam os centros</td></tr>
<tr><td>Dias sem treino</td><td>log + padronização</td><td>Cauda longa à direita</td></tr>
<tr><td>Tempo de casa</td><td>raiz + padronização</td><td>O log inverteria a cauda</td></tr>
<tr><td>% ao ar livre</td><td>só padronização</td><td>Vai de 0 a 100, sem cauda. Medido só em quem treinou: zero aqui é treino em ambiente fechado, não ausência de treino</td></tr></table></div>
<div class="duas">{curva(iner, "Cotovelo: dispersão dentro dos grupos (k = 1 vale 100)", lambda v: br(v, 0))}
{curva(sil, "Silhueta: separação entre os grupos", lambda v: br(v, 3))}</div>
<p class="source-note">Eixo horizontal: número de grupos (k). O cotovelo é o ponto mais distante da reta entre k = 1 e k = 8. A silhueta de
{br(sil[4], 2)} é baixa: os grupos são regiões de um contínuo, não blocos isolados. Plano, cadastro e saída não entram no agrupamento.</p></section>

<section id="saida"><p class="section-kicker">05 · Saída e resposta ao contato</p><h2>Quem mais sai não é quem mais responde</h2>
<div class="table-wrap"><table><tr><th>Persona</th><th class="num">Taxa histórica do grupo (60 dias)</th><th class="num">Campanha: sem contato</th>
<th class="num">Campanha: com contato</th><th class="num">Efeito do contato</th><th>Leitura</th></tr>{linhas_ef}</table></div>
<p class="source-note">Saída = desligou a renovação, cancelou ou expirou. Primeira coluna: {br(len(j), 0)} assinantes de 31/07, de 01/08 a 29/09 (média
{br(media)}%). Campanha: sorteio de 10/08/2026, saída até 30/09. A taxa de 60 dias dos Parados é alta porque a maioria deles foi contatada.
Nenhuma destas taxas é o risco de uma pessoa: esse vem do <a href="10_floresta.html">modelo</a>, assinante por assinante. "Firme" resiste à correção para várias comparações.</p></section>

<section id="prioridade"><p class="section-kicker">06 · Prioridade</p><h2>O que recomendamos</h2>
<div class="priority-grid">
<article class="priority-card"><h3>Agir agora: Regulares mensais</h3><p>Ao ar livre, propor o próximo desafio antes que o atual termine. Em ambiente
fechado, um desafio de constância. Desafio e cupom ajudaram; a escolha depende do retorno.</p></article>
<article class="priority-card"><h3>Não contatar: Parados</h3><p>Tirar da lista de campanhas. Qualquer ação nova começa por um teste pequeno, com controle.</p></article>
<article class="priority-card monitor"><h3>Testar: Irregulares</h3><p>No conjunto, o contato não teve efeito claro. O indício é de sinais opostos: {pp(ep.loc[(IRR, 'mensal'), 'efeito_pp'])}
no mensal e {pp(ep.loc[(IRR, 'anual'), 'efeito_pp'])} no anual.</p></article>
<article class="priority-card monitor"><h3>Monitorar: Veteranos e Regulares anuais</h3><p>Veteranos saem pouco. Nos Regulares anuais, o contato no conjunto não teve efeito claro
em sete semanas. Ao ar livre, só o desafio reduziu a saída ({pp(ad.efeito_pp)}): vale testar de novo.</p></article></div></section>

<section id="limites"><p class="section-kicker">07 · Limites</p><h2>O que este relatório não prova</h2>
<ul class="source-list"><li>O efeito vem de uma campanha só, com três ofertas, num único dia, por push e e-mail. Não vale para WhatsApp.</li>
<li>Não se sabe por que os Parados saem mais com o contato. A lembrança da cobrança é hipótese.</li>
<li>O objetivo foi escrito no cadastro e pode ter mudado.</li>
<li>Treino fora do app não aparece: um Parado pode treinar sem registrar.</li></ul>
<p class="footer-note">Detalhes: <a href="03b_variaveis.html">transformações</a> · <a href="09_personas.html">personas e comparação com o Artefato 1</a> ·
<a href="11_campanha_personas.html">campanha por persona</a>. Gerado por <code>notebooks/artefato_1_corrigido.py</code>.</p></section>
</div></main></body></html>"""
SAIDA.write_text(html, encoding="utf-8")
print(SAIDA.relative_to(RAIZ))
