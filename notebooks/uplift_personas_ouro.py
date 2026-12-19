"""Ouro + prata -> ouro: uplift_personas.csv (persona × plano × oferta), uplift_faixas.csv (regra 6) + artefatos/analises/11_campanha_personas.html.

Pergunta: em cada persona, o contato da campanha de 10/08/2026 mudou a decisão de sair, oferta por oferta,
contra o controle sorteado?

Regras (decisões I1–I6 no decisoes.md):
  1. Base: sorteados da campanha com persona em 31/07/2026 (segmentos_personas.csv) e renovação não desligada
     às 10h de 10/08/2026, a hora do envio. Quem decidiu sair entre 01/08 e 09/08 fica fora: a decisão é
     anterior ao contato. Quem assinou em agosto não tem persona em 31/07 e fica fora.
  2. Resultado: decisão de sair (renovação desligada, cancelamento ou expiração) de 10/08 10h a 30/09/2026.
  3. Efeito = taxa do grupo contatado − taxa do controle da mesma persona, em p.p., com intervalo de 95%
     (aproximação normal) e teste exato de Fisher. Negativo = menos saídas. Todos os sorteados contam, tenham
     aberto a mensagem ou não (intenção de tratar).
  4. São muitas comparações: o efeito é `firme` quando o p fica abaixo de 0,05 ÷ número de comparações do
     mesmo quadro (Bonferroni); `indício` quando só o intervalo de 95% exclui o zero; senão `sem efeito claro`.
  5. Quem já tinha desligado na hora do envio: o resultado é religar a renovação até 30/09.
  6. Efeito por risco: só nos Regulares mensais, em três faixas de igual tamanho do score de 31/07 (out-of-bag) de
     scores_floresta.csv. As faixas usam só o score, conhecido antes do envio.

O nome com "u" o põe depois de segmentos_personas_ouro.py e treino_floresta_ouro.py no laço do ouro.

Uso: .venv/bin/python notebooks/uplift_personas_ouro.py  (a partir da raiz do repo)
"""
import sys

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy.stats import fisher_exact

from _artefato import CORES, Pagina, layout_padrao
from _ouro import OURO, RAIZ, ler_prata

SAIDA = OURO / "uplift_personas.csv"
FAIXAS_SAIDA = OURO / "uplift_faixas.csv"   # regra 6: efeito por faixa de risco nos Regulares mensais
ENVIO, FIM = pd.Timestamp("2026-08-10 10:00"), pd.Timestamp("2026-10-01")
ORDEM = ["Parados", "Irregulares", "Regulares ao ar livre", "Regulares em ambiente fechado", "Veteranos"]
OFERTAS = ["desafio", "cupom", "conteudo"]
ROT = {"contatados": "qualquer oferta", "desafio": "desafio", "cupom": "cupom", "conteudo": "conteúdo"}
LIGADA = {"assinatura_iniciada": 1, "renovacao": 1, "renovacao_automatica_religada": 1, "periodo_carencia": 1,
          "renovacao_automatica_desligada": 0, "cancelamento_web": 0, "assinatura_expirada": 0}
SAIDA_EV = ["renovacao_automatica_desligada", "cancelamento_web", "assinatura_expirada"]


def br(x, d=1):
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".").replace("-", "−")


def pp(x):
    return ("+" if x > 0 else "") + br(x) + " p.p."


# --- 1. base -----------------------------------------------------------------------------------
if not (OURO / "segmentos_personas.csv").exists():
    sys.exit("falta dados/3.ouro/segmentos_personas.csv: rode notebooks/segmentos_personas_ouro.py antes")
pe = pd.read_csv(OURO / "segmentos_personas.csv")
hoje = pe[pe.data_ref == "2026-09-30"]
pe = pe[pe.data_ref == "2026-07-31"]
camp = ler_prata("campanha_ago26.csv", ["user_id", "grupo", "tratado", "abriu", "flag_inconsistente"])
camp = camp[camp.flag_inconsistente == 0]
ev = ler_prata("eventos_assinatura.csv", ["user_id", "seq_usuario", "data_hora_brt", "evento", "fase", "flag_apos_fim"],
               datas=["data_hora_brt"])
ev = ev[(ev.fase == "assinatura") & (ev.flag_apos_fim == 0) & ev.evento.isin(LIGADA)].sort_values(["user_id", "seq_usuario"])
antes = ev[ev.data_hora_brt < ENVIO].groupby("user_id").evento.last().map(LIGADA)
jan = ev[(ev.data_hora_brt >= ENVIO) & (ev.data_hora_brt < FIM)]
c = camp.merge(pe[["user_id", "segmento", "plano", "tempo_casa_dias", "treinos_semana"]], on="user_id", how="left")
c["ligada"] = c.user_id.map(antes)
# quem assinou em 10/08 depois das 10h não tem evento antes do envio; também não tem persona (regra 1)
assert c[c.segmento.notna()].ligada.notna().all(), "sorteado com persona e sem evento antes do envio"
c["saiu"] = c.user_id.isin(jan[jan.evento.isin(SAIDA_EV)].user_id).astype(int)
c["religou"] = c.user_id.isin(jan[jan.evento == "renovacao_automatica_religada"].user_id).astype(int)
b = c[c.segmento.isin(ORDEM) & (c.ligada == 1)].copy()
fora = {"decidiram sair antes do envio": int((c.segmento.isin(ORDEM) & (c.ligada == 0)).sum()),
        "já desligados em 31/07": int((c.segmento == "Já desligou").sum()),
        "assinaram em agosto": int(c.segmento.isna().sum())}
assert len(b) + sum(fora.values()) == len(c)

# --- 2. efeitos ----------------------------------------------------------------------------------


def efeito(d, oferta, y="saiu"):
    q = d[d.grupo == "controle"][y]
    x = d[d.tratado == 1][y] if oferta == "contatados" else d[d.grupo == oferta][y]
    if min(len(q), len(x)) < 30:
        return None
    p1, p0 = x.mean(), q.mean()
    ep = np.sqrt(p1 * (1 - p1) / len(x) + p0 * (1 - p0) / len(q))
    return {"oferta": oferta, "n_controle": len(q), "taxa_controle": 100 * p0, "n_contatados": len(x),
            "taxa_contatados": 100 * p1, "efeito_pp": 100 * (p1 - p0), "ic_inf": 100 * (p1 - p0 - 1.96 * ep),
            "ic_sup": 100 * (p1 - p0 + 1.96 * ep),
            "p_fisher": fisher_exact([[x.sum(), len(x) - x.sum()], [q.sum(), len(q) - q.sum()]])[1]}


def quadro(nome, cortes, ofertas):
    """Um quadro de comparações; a leitura corrige pelo número de comparações dele (regra 4)."""
    r = []
    for sg in ORDEM:
        for plano in cortes:
            d = b[(b.segmento == sg) & ((b.plano == plano) | (plano == "todos"))]
            for o in ofertas:
                e = efeito(d, o)
                if e:
                    r.append({"quadro": nome, "persona": sg, "plano": plano, **e})
    t = pd.DataFrame(r)
    fora_zero = (t.ic_inf > 0) | (t.ic_sup < 0)
    t["leitura"] = np.where(t.p_fisher < 0.05 / len(t), "firme", np.where(fora_zero, "indício", "sem efeito claro"))
    return t


geral = quadro("persona", ["todos"], ["contatados"])
oferta = quadro("persona × oferta", ["todos"], OFERTAS)
plano = quadro("persona × plano", ["mensal", "anual"], ["contatados"])
plano_of = quadro("persona × plano × oferta", ["mensal", "anual"], OFERTAS)
tab = pd.concat([geral, oferta, plano, plano_of], ignore_index=True)
tab.round(5).to_csv(SAIDA, index=False)
if not (OURO / "scores_floresta.csv").exists():
    sys.exit("falta dados/3.ouro/scores_floresta.csv: rode notebooks/treino_floresta_ouro.py antes")
sc = pd.read_csv(OURO / "scores_floresta.csv", usecols=["data_ref", "user_id", "score"])
FAIXAS = ["baixo", "médio", "alto"]
rm = b[b.segmento.isin(ORDEM[2:4]) & (b.plano == "mensal")].merge(sc[sc.data_ref == "2026-07-31"], on="user_id", validate="one_to_one")
rm["faixa"], lim = pd.qcut(rm.score, 3, labels=FAIXAS, retbins=True)
risco = pd.DataFrame([{"faixa": f_, **efeito(rm[rm.faixa == f_], "contatados")} for f_ in FAIXAS]).set_index("faixa")
# a regra 6 também vai para o ouro: a conta do ROI (notebooks/roi_retencao.py) lê o efeito e os cortes de cada faixa
risco.assign(score_de=lim[:-1], score_ate=lim[1:]).round(6).to_csv(FAIXAS_SAIDA)
ep_ = (risco.ic_sup - risco.ic_inf) / 3.92
dif_risco = risco.efeito_pp["alto"] - risco.efeito_pp["baixo"]
mg_risco = 1.96 * np.hypot(ep_["alto"], ep_["baixo"])
print(risco.round(2).to_string(), f"\nalto − baixo: {dif_risco:.1f} ± {mg_risco:.1f}")
rel = efeito(c[c.ligada == 0], "contatados", "religou")
g, po = geral.set_index("persona"), plano.set_index(["persona", "plano"])
of = oferta.set_index(["persona", "oferta"])
an = plano_of[(plano_of.persona == ORDEM[2]) & (plano_of.plano == "anual") & (plano_of.oferta == "desafio")].iloc[0]
mo = plano_of[plano_of.plano == "mensal"].set_index(["persona", "oferta"])
eq = b.groupby(["segmento", "tratado"]).agg(assinantes=("user_id", "size"), anual=("plano", lambda s: 100 * (s == "anual").mean()),
                                            casa=("tempo_casa_dias", "median"), treinos=("treinos_semana", "mean"))
pa = b[b.segmento == "Parados"]
pa_abriu = pa[pa.tratado == 1].groupby("abriu").saiu.agg(["size", "mean"])
print(f"{SAIDA.relative_to(RAIZ)}: {len(tab)} linhas · base {len(b)} · fora {fora}")
print(tab.round(3).drop(columns=["n_controle"]).to_string(index=False)); print(eq.round(1).to_string())
print(pa_abriu, rel)

# --- 3. página --------------------------------------------------------------------------------------
PA, IRR, AR, FE, VE = ORDEM
p = Pagina("11 · Quem responde ao contato: a campanha de agosto por persona",
           "Em cada persona, o contato de 10/08/2026 reduziu ou aumentou a decisão de sair?",
           "fonte: `dados/3.ouro/uplift_personas.csv`, gerada por `notebooks/uplift_personas_ouro.py` (decisões I1–I6)")
p.texto(f"""
**Regra.** {br(len(b), 0)} assinantes sorteados que ainda não tinham desligado a renovação na hora do envio, com a persona
medida antes, em 31/07/2026. Resultado: decidiu sair (desligou, cancelou ou expirou) até 30/09. Efeito = taxa de quem foi
contatado menos a do controle da mesma persona. Conta todo sorteado, tenha aberto a mensagem ou não.

**Por que aqui dá para falar em efeito.** O grupo foi sorteado. A diferença contra o controle é o que o contato mudou, e não
um retrato de quem já ia sair.
""")


def floresta(t, rotulo, altura):
    f = go.Figure()
    cor = {"firme": CORES[0], "indício": CORES[3], "sem efeito claro": "#9a9893"}
    y = [rotulo(r) for r in t.itertuples()]
    for lei, cr in cor.items():
        m = (t.leitura == lei).values
        d = t[m]
        f.add_trace(go.Scatter(x=d.efeito_pp, y=[v for v, k in zip(y, m) if k], mode="markers+text", name=lei,
                               marker=dict(color=cr, size=11), text=[br(v) for v in d.efeito_pp], textposition="top center",
                               error_x=dict(type="data", symmetric=False, array=d.ic_sup - d.efeito_pp,
                                            arrayminus=d.efeito_pp - d.ic_inf, color=cr),
                               customdata=np.stack([d.taxa_controle, d.taxa_contatados], axis=-1),
                               hovertemplate="%{y}: %{x:.1f} p.p.<br>controle %{customdata[0]:.1f}% · contatados "
                                             "%{customdata[1]:.1f}%<extra></extra>"))
    f.add_vline(x=0, line=dict(color="#52514e", width=1))
    layout_padrao(f, altura=altura)
    f.update_layout(hovermode="closest", margin=dict(l=270, t=64, b=60), separators=",.")
    f.update_traces(cliponaxis=False)
    f.update_xaxes(title_text="efeito na decisão de sair, em p.p. (à esquerda de zero = menos saídas)")
    f.update_yaxes(categoryorder="array", categoryarray=y[::-1])
    return f


p.secao("1. O contato ajuda os Regulares e prejudica os Parados")
p.figura(floresta(geral, lambda r: r.persona, 360), "Contatados (qualquer oferta) menos controle. Barra = intervalo de 95%.")
p.tabela(geral[["persona", "n_controle", "taxa_controle", "n_contatados", "taxa_contatados", "efeito_pp", "leitura"]].rename(
    columns={"n_controle": "controle", "taxa_controle": "saída no controle (%)", "n_contatados": "contatados",
             "taxa_contatados": "saída nos contatados (%)", "efeito_pp": "efeito (p.p.)"}), "",
    {"controle": "{:,.0f}", "contatados": "{:,.0f}", "saída no controle (%)": "{:.1f}",
     "saída nos contatados (%)": "{:.1f}", "efeito (p.p.)": "{:+.1f}"})
p.texto(f"""
- **Parados:** {br(g.loc[PA, 'taxa_controle'])}% saíram sem contato e {br(g.loc[PA, 'taxa_contatados'])}% com contato
  ({pp(g.loc[PA, 'efeito_pp'])}). Hipótese: pagam o anual sem usar, e a mensagem os lembra disso.
- **Regulares:** {pp(g.loc[AR, 'efeito_pp'])} ao ar livre e {pp(g.loc[FE, 'efeito_pp'])} em ambiente fechado.
- **Irregulares:** {pp(g.loc[IRR, 'efeito_pp'])}, {g.loc[IRR, 'leitura']} no conjunto. A seção 3 mostra que o plano importa.
- A saída alta dos Parados na página [09 · Quem são os assinantes](09_personas.html) mistura os contatados e o controle. Sem
  contato, eles estão entre os que menos saem.
""")

p.secao("2. Nenhuma oferta se destacou das outras com segurança")

f = go.Figure()
for o, cr in zip(OFERTAS, [CORES[0], CORES[1], CORES[2]]):
    d = oferta[oferta.oferta == o].set_index("persona").reindex(ORDEM)
    f.add_trace(go.Bar(x=ORDEM, y=d.efeito_pp, name=ROT[o], marker_color=cr, text=[br(v) for v in d.efeito_pp],
                       textposition="outside", hovertemplate="%{x}: %{y:.1f} p.p.<extra>" + ROT[o] + "</extra>"))
layout_padrao(f, "efeito (p.p.)", altura=380)
f.update_layout(barmode="group", margin=dict(t=48), separators=",.")
f.update_yaxes(range=[oferta.efeito_pp.min() - 5, oferta.efeito_pp.max() + 5], zeroline=True, zerolinecolor="#52514e")
p.figura(f, "Efeito de cada oferta contra o mesmo controle da persona. Negativo = menos saídas.")
o2 = oferta.assign(oferta=oferta.oferta.map(ROT))
p.tabela(o2[["persona", "oferta", "n_contatados", "efeito_pp", "ic_inf", "ic_sup", "leitura"]].rename(
    columns={"n_contatados": "contatados", "efeito_pp": "efeito (p.p.)", "ic_inf": "de", "ic_sup": "até"}), "",
    {"contatados": "{:,.0f}", "efeito (p.p.)": "{:+.1f}", "de": "{:+.1f}", "até": "{:+.1f}"})
p.texto(f"""
- **Regulares ao ar livre:** desafio {pp(of.loc[(AR, 'desafio'), 'efeito_pp'])}, cupom {pp(of.loc[(AR, 'cupom'), 'efeito_pp'])}
- **Regulares em ambiente fechado:** desafio {pp(of.loc[(FE, 'desafio'), 'efeito_pp'])}, cupom {pp(of.loc[(FE, 'cupom'), 'efeito_pp'])}
- **Só no plano mensal, a ordem muda:** ao ar livre, desafio {pp(mo.loc[(AR, 'desafio'), 'efeito_pp'])} e cupom
  {pp(mo.loc[(AR, 'cupom'), 'efeito_pp'])}; em ambiente fechado, desafio {pp(mo.loc[(FE, 'desafio'), 'efeito_pp'])} e cupom
  {pp(mo.loc[(FE, 'cupom'), 'efeito_pp'])}
- Os intervalos das ofertas se sobrepõem, então esta página não diz qual é a melhor. O desafio não tem custo de desconto e o
  cupom tem: a escolha sai da conta de retorno.
- Nos Parados, as três ofertas aumentam a saída. O problema é o contato, não a oferta.
""")

p.secao("3. O ganho está no plano mensal")
p.figura(floresta(plano, lambda r: f"{r.persona} · {r.plano}", 480),
         "Qualquer oferta, por persona e plano. Combinação com menos de 30 pessoas num dos lados fica fora (Parados mensais).")
alvo = hoje[hoje.segmento.isin([AR, FE]) & (hoje.plano == "mensal")]
p.texto(f"""
- **Regulares mensais:** {pp(po.loc[(AR, 'mensal'), 'efeito_pp'])} ao ar livre e {pp(po.loc[(FE, 'mensal'), 'efeito_pp'])} em ambiente
  fechado. No anual, {pp(po.loc[(AR, 'anual'), 'efeito_pp'])} e {pp(po.loc[(FE, 'anual'), 'efeito_pp'])}, sem efeito claro.
- **Uma exceção no anual:** ao ar livre, o desafio sozinho deu {pp(an.efeito_pp)} ({an.leitura}); cupom e conteúdo, perto de zero.
- **Irregulares:** {pp(po.loc[(IRR, 'mensal'), 'efeito_pp'])} no mensal e {pp(po.loc[(IRR, 'anual'), 'efeito_pp'])} no anual. Os sinais opostos
  são um indício a testar, não um resultado firme.
- O anual decide meses antes de expirar, e a janela aqui é de sete semanas: efeito que apareça só na renovação não é visto.
""")

p.secao("4. Nos Regulares mensais, o contato ajudou em todas as faixas de risco")
p.tabela(risco.reset_index()[["faixa", "n_controle", "taxa_controle", "n_contatados", "taxa_contatados", "efeito_pp", "ic_inf", "ic_sup"]].rename(
    columns={"faixa": "risco no modelo", "n_controle": "controle", "taxa_controle": "saída no controle (%)", "n_contatados": "contatados",
             "taxa_contatados": "saída nos contatados (%)", "efeito_pp": "efeito (p.p.)", "ic_inf": "de", "ic_sup": "até"}),
    "Regulares mensais em três faixas iguais do score de 31/07/2026",
    {"controle": "{:,.0f}", "contatados": "{:,.0f}", "saída no controle (%)": "{:.1f}", "saída nos contatados (%)": "{:.1f}",
     "efeito (p.p.)": "{:+.1f}", "de": "{:+.1f}", "até": "{:+.1f}"})
p.texto(f"""
- **O modelo ordena este grupo.** Sem contato, saíram {br(risco.taxa_controle['baixo'])}% na faixa baixa e {br(risco.taxa_controle['alto'])}%
  na alta. O score vem da página [10 · Random forest](10_floresta.html).
- **O efeito é maior no risco alto, mas sem certeza.** São {pp(risco.efeito_pp['alto'])} contra {pp(risco.efeito_pp['baixo'])}; a diferença de
  {br(abs(dif_risco))} p.p. tem margem de {br(mg_risco)} p.p.
- **Para o plano:** oferta sem custo pode ir a todos os Regulares mensais. Oferta que custa começa pelo risco alto.
""")

p.secao("5. O que isso sugere para o plano")
p.texto(f"""
- **Agir:** Regulares mensais, {br(len(alvo), 0)} assinantes em 30/09/2026. A oferta, desafio ou cupom, depende do retorno.
- **Não contatar:** Parados ({br((hoje.segmento == PA).sum(), 0)} em 30/09). Qualquer ação com eles precisa de teste pequeno antes.
- **Testar:** Irregulares, separando mensal de anual.
- **Sem urgência:** Veteranos, que já saem pouco.
- Risco alto não basta para escolher quem contatar. O modelo diz quem tende a sair; esta página diz em quem o contato ajuda.
""")

p.secao("6. O que pode enganar")
eqt = eq.reset_index()
eqt["segmento"] = pd.Categorical(eqt.segmento, ORDEM)
eqt = eqt.sort_values(["segmento", "tratado"])
eqt["tratado"] = eqt.tratado.map({0: "controle", 1: "contatados"})
p.tabela(eqt.rename(columns={"segmento": "persona", "tratado": "lado", "anual": "% anual", "casa": "dias de casa (mediana)",
                             "treinos": "treinos/semana (média)"}), "O sorteio ficou equilibrado dentro das personas",
         {"assinantes": "{:,.0f}", "% anual": "{:.0f}", "dias de casa (mediana)": "{:,.0f}", "treinos/semana (média)": "{:.1f}"})
p.texto(f"""
- **Parados que não abriram também saíram mais:** {br(100 * pa_abriu.loc[0, 'mean'])}% entre os que não abriram e
  {br(100 * pa_abriu.loc[1, 'mean'])}% entre os que abriram. O efeito não depende da abertura registrada; pode vir de ver a notificação
  sem tocar nela. O mecanismo não está provado.
- **Uma campanha só**, com três mensagens, num único dia, por push e e-mail. Outra mensagem ou outro canal, como WhatsApp, pode
  ter outro efeito.
- **Muitas comparações.** "Firme" resiste à correção de Bonferroni dentro do quadro; "indício" não resiste.
- **Quem já tinha desligado** não religou mais com o contato: {br(rel['taxa_contatados'])}% contra {br(rel['taxa_controle'])}% no controle.
""")
p.secao("Perguntas para a próxima etapa")
p.texto("""
- O grupo assume "agir nos Regulares mensais e não contatar Parados" como recomendação?
- Com o custo de cada oferta, até que faixa de risco o cupom se paga?
""")
print(f"artefato: {p.salvar('11_campanha_personas.html').relative_to(RAIZ)}")
