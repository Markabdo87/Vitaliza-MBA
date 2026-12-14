"""Base de modelagem do churn em qualquer data de referência: variáveis até a data, saída nos 60 dias seguintes.

As tabelas de segmentação só existem em 31/07 e 30/09/2026. O teste separado no tempo (enunciado,
objetivo 4) precisa de uma data anterior, então as mesmas regras são refeitas aqui para uma data
qualquer. `treino_floresta_ouro.py` confere que, em 31/07 e 30/09, o resultado é idêntico ao de
`segmentos_personas.csv`.

Regras: base e saída L1/L2; variáveis de treino L3 e V3; comportamento N2; personas Y2–Y7.
Novas aqui, todas conhecidas na data de referência:
  - `dias_ate_renovar`: dias até a próxima cobrança prevista (último início ou renovação + 30 dias no mensal,
    + 365 no anual). Cobrança já vencida conta 0. Para quem desligou, é o dia em que a assinatura acaba.
  - ESTADO: renovação desligada, última cobrança recusada e ainda não paga, quantas vezes desligou, religou e
    renovou. O evento `periodo_carencia` não entra: tem a data da recusa, mas só existe nas recusas que
    terminaram em perda (1.321 de 1.321; nenhuma das 1.881 recuperadas), ou seja, revela o desfecho.
  - PERSONA: persona de comportamento e distância aos quatro centros do k-means (`Personas`).
  - TEXTO: prazo escrito no objetivo do cadastro ("10k dia 12/09", "casamento daqui 8 semanas"), lido por
    expressão regular e ancorado na data da resposta; nível e dias por semana planejados.
  - OUTRAS: último valor pago, aquisição, dias ativos, sessões do mês, amigos que saíram.
"""
import re

import numpy as np
import pandas as pd

from _metricas_segmentacao import agrupa
from _ouro import ler_prata
from sklearn.preprocessing import StandardScaler

AR_LIVRE = ["corrida", "caminhada", "pedal"]
INICIO_ARQUIVO = pd.Timestamp("2026-01-01")            # começo de atividades.parquet
CICLO = {"mensal": 30, "anual": 365}
HORIZONTE = 60
RENOVACAO = {
    "assinatura_iniciada": "ligada", "renovacao": "ligada", "renovacao_automatica_religada": "ligada",
    "renovacao_automatica_desligada": "desligada", "cancelamento_web": "desligada",
    "periodo_carencia": "em carência"}
EVENTOS_SAIDA = ["renovacao_automatica_desligada", "cancelamento_web", "assinatura_expirada"]

# variável -> nome na página
VARIAVEIS = {
    "treinos_semana": "treinos por semana (12 semanas)", "treinos_30d": "treinos em 30 dias",
    "tendencia_treino": "tendência de treino", "dias_sem_treino": "dias sem treino",
    "pct_ar_livre": "% de treinos ao ar livre", "km_treino": "km por treino ao ar livre",
    "pct_gps_falho": "% de treinos com GPS falho", "sessoes_app": "sessões no app por mês",
    "conexoes": "conexões recíprocas", "posts_90d": "posts em 90 dias",
    "problemas_90d": "chamados + GPS falho em 90 dias", "recusas_180d": "recusas de cobrança em 180 dias",
    "tempo_casa_dias": "tempo de casa", "dias_ate_renovar": "dias até a próxima renovação",
    "plano_mensal": "plano mensal", "canal_loja": "paga pela loja", "android": "celular android",
    "tem_relogio": "relógio conectado"}
ESTADO = {
    "desligada": "renovação já desligada", "pendente": "última cobrança recusada",
    "n_desligou": "vezes que desligou a renovação", "n_religou": "vezes que religou a renovação",
    "n_renov": "renovações já feitas"}
NOMES_KM = ["Irregulares", "Regulares ao ar livre", "Regulares em ambiente fechado", "Veteranos"]
PERSONAS = ["Parados", *NOMES_KM]
PERSONA = {**{f"p_{i}": f"persona: {n}" for i, n in enumerate(PERSONAS)},
           **{f"dist_{i}": f"distância ao centro de {n}" for i, n in enumerate(NOMES_KM, 1)}}
TEXTO = {
    "tem_prazo": "objetivo do cadastro tem prazo", "dias_prazo": "dias até o prazo do objetivo",
    "prazo_passou": "prazo do objetivo já passou", "resposta_util": "escreveu um objetivo",
    "iniciante": "iniciante", "dias_plan": "dias por semana planejados", "gap_plano": "planejado menos feito"}
OUTRAS = {
    "valor_pago": "último valor pago", "aq_influenciador": "veio de influenciador", "aq_organico": "aquisição orgânica",
    "aq_indicacao": "veio por indicação", "dias_ativos_14": "dias com treino em 14 dias",
    "dias_ativos_30": "dias com treino em 30 dias", "sessoes_mes": "sessões no app no mês",
    "sessoes_queda": "variação de sessões no mês", "amigos_sairam": "amigos que saíram em 120 dias",
    "pct_amigos_sairam": "% dos amigos que saíram em 120 dias"}

MESES = ["janeiro", "fevereiro", "mar[çc]o", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]


def prazo_do_texto(texto, dia):
    """Data escrita no objetivo, ancorada no dia da resposta; NaT se não houver.

    "daqui 8 semanas" soma à data; "12/09", "18 de outubro" e "em março" (dia 15) valem para a próxima
    ocorrência depois da resposta."""
    if not isinstance(texto, str) or pd.isna(dia):
        return pd.NaT
    t, dia = texto.lower(), dia.normalize()
    m = re.search(r"(\d+)\s*(semana|m[eê]s|dia)", t) if "daq" in t else None
    if m:
        return dia + pd.Timedelta(days=int(m[1]) * {"s": 7, "m": 30, "d": 1}[m[2][0]])
    m = re.search(r"\b(\d{1,2})/(\d{1,2})\b", t)
    d, mes = (int(m[1]), int(m[2])) if m else (None, None)
    if not m:
        for i, nome in enumerate(MESES, 1):
            m = re.search(r"(?:(\d{1,2})\s+de\s+)?\b" + nome + r"\b", t)
            if m:
                d, mes = int(m[1] or 15), i
                break
    if mes is None:
        return pd.NaT
    try:
        x = pd.Timestamp(dia.year, mes, d)
    except ValueError:
        return pd.NaT
    return x if x >= dia else x + pd.DateOffset(years=1)


class Personas:
    """Padronização, centros e nomes do k-means das personas (Y2–Y4), ajustados numa base.

    Ajusta em quem treinou e não desligou; `aplica` classifica qualquer assinante, também quem já desligou,
    só para dar variáveis ao modelo: a lista "Já desligou" continua sendo a leitura de negócio."""

    @staticmethod
    def _matriz(d):
        return np.column_stack([np.log1p(d.treinos_semana), np.log1p(d.dias_sem_treino),
                                np.sqrt(d.tempo_casa_dias), d.pct_ar_livre]).astype(float)

    def __init__(self, b):
        a = b[(b.renovacao != "desligada") & (b.treinos_12s > 0)]
        self.esc = StandardScaler().fit(self._matriz(a))
        self.km = agrupa(self.esc.transform(self._matriz(a)), 4)
        med = a.groupby(self.km.labels_)[["treinos_semana", "tempo_casa_dias", "pct_ar_livre"]].median()
        fechado = med.pct_ar_livre.idxmin()
        veterano = med.drop(index=fechado).tempo_casa_dias.idxmax()
        resto = med.drop(index=[fechado, veterano]).treinos_semana
        self.grupo = dict(zip(NOMES_KM, [resto.idxmin(), resto.idxmax(), fechado, veterano]))

    def aplica(self, b):
        dist = self.km.transform(self.esc.transform(self._matriz(b)))
        nome = {g: n for n, g in self.grupo.items()}
        persona = np.where(b.treinos_12s > 0, pd.Series(dist.argmin(axis=1)).map(nome), "Parados")
        return b.assign(persona=persona,
                        **{f"dist_{i}": dist[:, self.grupo[n]] for i, n in enumerate(NOMES_KM, 1)},
                        **{f"p_{i}": (persona == n).astype(int) for i, n in enumerate(PERSONAS)})


class Prata:
    """Lê a prata uma vez; `base(ref)` monta a base de cada data."""

    def __init__(self):
        a = ler_prata("assinaturas.csv", ["user_id", "plano_atual", "canal", "inicio", "data_fim", "flag_cortesia"],
                      datas=["inicio", "data_fim"])
        self.ass = a[a.flag_cortesia == 0].rename(columns={"plano_atual": "plano"})
        self.usu = ler_prata("usuarios.csv", ["user_id", "sistema", "relogio_conectado", "data_cadastro",
                                              "canal_aquisicao"],
                             datas=["data_cadastro"])
        ev = ler_prata("eventos_assinatura.csv", ["user_id", "seq_usuario", "data_hora_brt", "evento", "fase",
                                                  "flag_apos_fim"], datas=["data_hora_brt"])
        self.ev = ev.sort_values(["user_id", "seq_usuario"])
        self.atv = ler_prata("atividades.parquet", ["user_id", "inicio_brt", "tipo", "gps_ok", "distancia_km"])
        self.uso = ler_prata("uso_mensal.csv", ["user_id", "mes", "sessoes_app"])
        am = ler_prata("amizades.csv", ["seguidor_id", "seguido_id", "desde", "reciproco",
                                          "flag_id_invalido"], datas=["desde"])
        self.ami = am[(am.reciproco == 1) & (am.flag_id_invalido == 0)]
        self.feed = ler_prata("feed_posts.csv", ["user_id", "data_hora"], datas=["data_hora"])
        self.tick = ler_prata("tickets_suporte.csv", ["user_id", "aberto_em"], datas=["aberto_em"])
        pag = ler_prata("pagamentos.csv", ["user_id", "data_hora_brt", "status", "valor"],
                        datas=["data_hora_brt"])
        self.recusa = pag[pag.status == "recusado"]
        self.cobranca = pag[pag.status.isin(["aprovado", "recusado"])].sort_values("data_hora_brt")
        self.pago = pag[pag.status == "aprovado"].sort_values("data_hora_brt")
        o = ler_prata("onboarding.csv", ["user_id", "respondido_em", "objetivo_texto", "flag_objetivo_sem_conteudo",
                                         "nivel", "dias_por_semana"], datas=["respondido_em"])
        o["prazo"] = pd.to_datetime([prazo_do_texto(t, d) for t, d in zip(o.objetivo_texto, o.respondido_em)])
        self.onb = o.set_index("user_id", verify_integrity=True)

    def base(self, ref, com_desligados=False):
        """Pagantes ativos em `ref` (só os de renovação não desligada, ou todos), variáveis até `ref`, `saiu_60d`
        (decidiu sair: desligou, cancelou ou expirou) e `expirou_60d` (só o fim, alvo das aulas 6 a 8).

        As duas ficam vazias quando a janela de 60 dias passa do corte dos dados (30/09/2026)."""
        ref = pd.Timestamp(ref)
        d = ref + pd.Timedelta(days=1)                                 # tudo abaixo usa < d
        b = self.ass[(self.ass.inicio < d) & (self.ass.data_fim.isna() | (self.ass.data_fim >= d))]
        b = b.merge(self.usu, on="user_id", how="left", validate="one_to_one").set_index("user_id")

        e = self.ev[(self.ev.fase == "assinatura") & (self.ev.data_hora_brt < d) & (self.ev.flag_apos_fim == 0)]
        b["renovacao"] = e[e.evento.isin(list(RENOVACAO))].groupby("user_id").evento.last().map(RENOVACAO)
        assert b.renovacao.notna().all(), "assinante sem evento de renovação"
        if not com_desligados:
            b = b[b.renovacao != "desligada"].copy()
        ult = e[e.evento.isin(["assinatura_iniciada", "renovacao"])].groupby("user_id").data_hora_brt.max()
        prox = ult.reindex(b.index).dt.normalize() + pd.to_timedelta(b.plano.map(CICLO), unit="D")
        assert prox.notna().all(), "assinante sem início nem renovação no log"
        b["dias_ate_renovar"] = (prox - ref).dt.days.clip(lower=0)

        def conta(df, col, dias):
            m = (df[col] < d) & (df[col] >= d - pd.Timedelta(days=dias))
            return df[m].groupby("user_id").size().reindex(b.index).fillna(0)

        t = self.atv[self.atv.inicio_brt < d]
        j = t[t.inicio_brt >= d - pd.Timedelta(days=84)]
        fora = j[j.tipo.isin(AR_LIVRE)]
        n12, nfora = conta(t, "inicio_brt", 84), fora.groupby("user_id").size().reindex(b.index).fillna(0)
        dias_cad = (ref - b.data_cadastro.dt.normalize()).dt.days + 1
        b["treinos_12s"] = n12
        b["treinos_semana"] = n12 / (dias_cad.clip(upper=84) / 7)
        b["treinos_30d"] = conta(t, "inicio_brt", 30)
        b["tendencia_treino"] = np.log((b.treinos_30d + 1) / ((conta(t, "inicio_brt", 90) - b.treinos_30d) / 2 + 1))
        ultimo = t.groupby("user_id").inicio_brt.max().dt.normalize().reindex(b.index)
        b["dias_sem_treino"] = (ref - ultimo.fillna(b.inicio.clip(lower=INICIO_ARQUIVO))).dt.days
        b["pct_ar_livre"] = np.where(n12 > 0, 100 * nfora / n12.clip(lower=1), 0.0)
        b["km_treino"] = fora.groupby("user_id").distancia_km.median().reindex(b.index).fillna(0)
        falho = fora[~fora.gps_ok].groupby("user_id").size().reindex(b.index).fillna(0)
        b["pct_gps_falho"] = np.where(nfora > 0, 100 * falho / nfora.clip(lower=1), 0.0)
        meses = [str(m) for m in pd.period_range(ref.to_period("M") - 2, ref.to_period("M"))]
        b["sessoes_app"] = (self.uso[self.uso.mes.isin(meses)].groupby("user_id").sessoes_app.sum() / 3
                            ).reindex(b.index).fillna(0)
        b["conexoes"] = self.ami[self.ami.desde <= ref].groupby("seguidor_id").size().reindex(b.index).fillna(0)
        b["posts_90d"] = conta(self.feed, "data_hora", 90)
        b["problemas_90d"] = conta(self.tick, "aberto_em", 90) + conta(t[~t.gps_ok], "inicio_brt", 90)
        b["recusas_180d"] = conta(self.recusa, "data_hora_brt", 180)
        b["tempo_casa_dias"] = (ref - b.inicio).dt.days
        b["plano_mensal"] = (b.plano == "mensal").astype(int)
        b["canal_loja"] = (b.canal != "site").astype(int)
        b["android"] = (b.sistema == "android").astype(int)
        b["tem_relogio"] = (b.relogio_conectado.fillna("nenhum") != "nenhum").astype(int)

        b["desligada"] = (b.renovacao == "desligada").astype(int)
        b["pendente"] = (self.cobranca[self.cobranca.data_hora_brt < d].groupby("user_id").status.last()
                         .reindex(b.index) == "recusado").astype(int)
        for col, evento in [("n_desligou", "renovacao_automatica_desligada"),
                            ("n_religou", "renovacao_automatica_religada"), ("n_renov", "renovacao")]:
            b[col] = e[e.evento == evento].groupby("user_id").size().reindex(b.index).fillna(0)

        o = self.onb[self.onb.respondido_em < d].reindex(b.index)
        dias = (o.prazo - ref).dt.days
        b["tem_prazo"], b["prazo_passou"] = dias.notna().astype(int), (dias < 0).astype(int)
        b["dias_prazo"] = dias.clip(-999, 999).fillna(-1500)           # sem prazo: valor fora da escala
        b["resposta_util"] = (o.objetivo_texto.notna() & (o.flag_objetivo_sem_conteudo == 0)).astype(int)
        b["iniciante"] = (o.nivel == "iniciante").astype(int)
        b["dias_plan"] = o.dias_por_semana.fillna(-1)
        b["gap_plano"] = np.where(o.dias_por_semana.notna(), o.dias_por_semana - b.treinos_semana, -10)

        b["valor_pago"] = self.pago[self.pago.data_hora_brt < d].groupby("user_id").valor.last().reindex(b.index).fillna(-1)
        for c in ["influenciador", "organico", "indicacao"]:
            b[f"aq_{c}"] = (b.canal_aquisicao == c).astype(int)
        for k in (14, 30):
            j = t[t.inicio_brt >= d - pd.Timedelta(days=k)]
            b[f"dias_ativos_{k}"] = j.inicio_brt.dt.normalize().groupby(j.user_id).nunique().reindex(b.index).fillna(0)
        mes = [self.uso[self.uso.mes == m].set_index("user_id").sessoes_app.reindex(b.index).fillna(0) for m in meses[-2:]]
        b["sessoes_mes"], b["sessoes_queda"] = mes[1], mes[1] - mes[0]
        am = self.ami[(self.ami.desde <= ref) & self.ami.seguidor_id.isin(b.index)]
        f = am.seguido_id.map(self.ass.set_index("user_id").data_fim)
        saiu = ((f < d) & (f >= d - pd.Timedelta(days=120))).astype(int).groupby(am.seguidor_id)
        b["amigos_sairam"] = saiu.sum().reindex(b.index).fillna(0)
        b["pct_amigos_sairam"] = 100 * saiu.mean().reindex(b.index).fillna(0)

        fim = d + pd.Timedelta(days=HORIZONTE)
        if fim <= pd.Timestamp("2026-10-01"):
            w = self.ev[(self.ev.data_hora_brt >= d) & (self.ev.data_hora_brt < fim)
                        & self.ev.evento.isin(EVENTOS_SAIDA)]
            b["saiu_60d"] = b.index.isin(w.user_id).astype(int)
            b["expirou_60d"] = (b.data_fim.notna() & (b.data_fim < fim)).astype(int)
        else:
            b["saiu_60d"] = b["expirou_60d"] = np.nan
        assert b[[*VARIAVEIS, *ESTADO, *TEXTO, *OUTRAS]].notna().all().all(), "variável sem valor"
        return b.reset_index().assign(data_ref=ref.date().isoformat())
