"""Lógica do app de retenção da Vitaliza: score do modelo, explicação, regra de contato e mensagem gerada por IA.

A interface (`app/app.py`, Marimo) só chama as funções daqui. Tudo que o app mostra vem de dois arquivos do ouro,
gerados pelos notebooks:
  - `dados/3.ouro/floresta.pkl`: a random forest treinada em 31/07/2026 (`treino_floresta_ouro.py`, J1–J11);
  - `dados/3.ouro/vitrine_app.csv`: os 14.753 pagantes de 30/09/2026 com as variáveis do modelo e a regra de
    contato (`vitrine_app_ouro.py`, AP1–AP6), mais `vitrine_app_medianas.csv`.

A mensagem é escrita por um LLM (AP12). Com `OPENROUTER_API_KEY` no `.env` da raiz (fora do git), o app chama o
OpenRouter com `z-ai/glm-5.3:free` (US$ 0 por token; AP13); com `ANTHROPIC_API_KEY`, chama o Claude Sonnet 5.5 (AP7).
Se as duas existirem, vale o OpenRouter. `VITALIZA_MODELO_IA` troca o modelo. Sem chave, o app funciona e mostra o prompt.
"""
from __future__ import annotations

import json
import os
import pickle
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
OURO = RAIZ / "dados" / "3.ouro"
sys.path.insert(0, str(RAIZ / "notebooks"))
from _floresta import preve_arvore  # noqa: E402  (o mesmo código que treinou a floresta)



def _carrega_env():
    """Lê o .env da raiz (fora do git) sem sobrescrever o que já está no ambiente."""
    try:
        from dotenv import load_dotenv
        load_dotenv(RAIZ / ".env", override=False)
    except ImportError:
        pass


_carrega_env()
PROVEDOR = "openrouter" if os.environ.get("OPENROUTER_API_KEY") else "anthropic"          # AP12
MODELO_IA = os.environ.get("VITALIZA_MODELO_IA",
                           "z-ai/glm-5.3:free" if PROVEDOR == "openrouter" else "claude-sonnet-5-5")
# US$ por 1 milhão de tokens (entrada, saída): tabela da Anthropic (03/11/2026) e do OpenRouter (15/12/2026)
PRECOS = {"claude-sonnet-5-5": (2.00, 10.00), "z-ai/glm-5.3:free": (0.0, 0.0), "z-ai/glm-5.3": (0.07, 1.40),
          "meta/muse-ember": (0.10, 0.50)}
PAGO = {"z-ai/glm-5.3:free": "z-ai/glm-5.3"}       # versão paga de cada modelo grátis (mesmo modelo)
PRECO_ENTRADA, PRECO_SAIDA = PRECOS["claude-sonnet-5-5"]    # modelo da conta de custo do ROI (AP7, B20)
CAMBIO = 5.70                                                # câmbio da planilha de ROI (B14)

EXEMPLOS = {  # os três clientes do slide 4 do Board Deck (scores_floresta.csv, 30/09/2026)
    "u_4ebb135e": "Cliente 1 · Regulares ao ar livre, mensal",
    "u_d73da443": "Cliente 2 · Regulares em ambiente fechado, mensal",
    "u_c29dc8c1": "Cliente 3 · Parados, anual (não acordar)",
}

PERSONAS = {  # descrição de cada persona (artefatos/analises/09_personas.html), usada no briefing da IA
    "Parados": "não treina desde o cadastro ou há 12 semanas ou mais; quase todos no plano anual; hipótese do grupo: "
               "o objetivo com data já passou",
    "Irregulares": "treina pouco mais de uma vez por semana, quase sempre ao ar livre, há menos de um ano no app; "
                   "hipótese do grupo: o hábito ainda não se firmou",
    "Regulares ao ar livre": "treina perto de 3 vezes por semana ao ar livre, cerca de 6 meses de casa; hipótese do grupo: "
                             "quando a prova ou meta com data passa, falta o próximo objetivo",
    "Regulares em ambiente fechado": "treina 2 a 3 vezes por semana em ambiente fechado, cerca de 7 meses de casa; "
                                     "hipótese do grupo: a rotina ainda é recente e, no mensal, o reajuste de março pesa "
                                     "a cada cobrança",
    "Veteranos": "assina há mais de 4 anos e treina cerca de 2 vezes por semana",
    "Já desligou": "desligou a renovação automática; a assinatura termina no fim do período pago",
}

OFERTAS = {  # ofertas do case (enunciado, seção 03)
    "desafio de 6 semanas": "Desafio de 6 semanas montado para a rotina da pessoa. Sem custo e sem desconto.",
    "desafio + cupom 30% por 3 meses": "Desafio de 6 semanas montado para a rotina da pessoa e 30% de desconto nas "
                                       "próximas 3 mensalidades do plano mensal (de R$ 39,90 por R$ 27,93).",
    "plano de treino personalizado": "Plano de treino personalizado pronto no app. Sem custo e sem desconto.",
    "pausa de 60 dias": "Pausa da assinatura por até 60 dias, sem cobrança no período, em vez de encerrar.",
}

ROTULOS = {  # variáveis do prompt (briefing do slide 4 do deck) e como aparecem para o usuário do app
    "treinos_semana": "treinos por semana (12 semanas)",
    "treinos_30d": "treinos nos últimos 30 dias",
    "dias_sem_treino": "dias desde o último treino",
    "tempo_casa_dias": "dias de assinatura",
    "pct_ar_livre": "% de treinos ao ar livre",
    "km_treino": "km por treino ao ar livre",
    "dias_ate_renovar": "dias até a próxima renovação",
}

SISTEMA = """Você escreve mensagens de retenção da Vitaliza, app brasileiro de treino por assinatura (corrida, \
caminhada, pedal, treinos guiados em vídeo e rede social de treino).

Tom: parceiro de treino. Português do Brasil, "você", frases curtas, positivo e concreto. No máximo um emoji.

Regras que não mudam:
- Ofereça só a oferta informada, com as condições exatas. Não invente desconto, prazo, brinde ou recurso do app.
- Nunca fale de risco, previsão, score, cancelamento, saída ou "sentimos sua falta" por inatividade cobrada.
- Nunca fale de saúde, peso, corpo, doença ou resultado prometido.
- Use no máximo dois dados do assinante, de forma natural (ex.: "seus treinos de 6 km ao ar livre"), sem citar \
números internos como score ou percentil.
- Não diga qual modalidade a pessoa treina (corrida, pedal, caminhada, força, yoga…): os dados não informam. Fale \
de "treinos".
- O score serve só para calibrar a urgência do convite, nunca para ser mencionado.

Formato:
- push: título com até 40 caracteres e texto com até 120 caracteres;
- e-mail: assunto com até 60 caracteres e corpo de 60 a 120 palavras, terminando com um convite claro para abrir \
o app;
- roteiro_cs: só quando o canal for CS; abertura de até 80 palavras para o atendente falar. Nos outros casos, "".
- dados_usados: os dados do assinante que você usou no texto."""

ESQUEMA = {
    "type": "object",
    "properties": {
        "push_titulo": {"type": "string"},
        "push_texto": {"type": "string"},
        "email_assunto": {"type": "string"},
        "email_corpo": {"type": "string"},
        "roteiro_cs": {"type": "string"},
        "dados_usados": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["push_titulo", "push_texto", "email_assunto", "email_corpo", "roteiro_cs", "dados_usados"],
    "additionalProperties": False,
}

DESCONTO = r"desconto|\d+\s*%\s*(off|de\s+desc|mais\s+barat|a\s+menos)"   # oferta de preço menor (AP14)

PROIBIDAS = {  # palavras que o briefing proíbe; a revisão marca a mensagem para um humano olhar
    "risco": r"\brisco", "cancelamento": r"cancel", "score": r"\bscore", "saúde": r"sa[uú]de",
    "peso": r"\bpeso\b|emagrec", "doença": r"doen[cç]a", "previsão": r"previs", "corpo": r"\bcorpo\b",
    "sentimos sua falta": r"sentimos sua falta",
    "modalidade": r"\bcorr(e|er|ida|idas|endo)\b|pedal|\bbike|bicicleta|ciclis|caminhad|nata[cç]|muscula|\byoga",
}


@dataclass
class Dados:
    modelo: dict
    base: pd.DataFrame
    medianas: pd.DataFrame
    variaveis: list[str] = field(default_factory=list)


def carrega(ouro: Path = OURO) -> Dados:
    faltam = [n for n in ("floresta.pkl", "vitrine_app.csv", "vitrine_app_medianas.csv") if not (ouro / n).exists()]
    if faltam:
        raise FileNotFoundError(f"faltam no ouro: {', '.join(faltam)}. Rode treino_floresta_ouro.py e "
                                "vitrine_app_ouro.py (ver README do app).")
    with open(ouro / "floresta.pkl", "rb") as arq:
        modelo = pickle.load(arq)
    base = pd.read_csv(ouro / "vitrine_app.csv").set_index("user_id", drop=False)
    medianas = pd.read_csv(ouro / "vitrine_app_medianas.csv", index_col=0)
    return Dados(modelo, base, medianas, list(modelo["variaveis"]))


def score(d: Dados, linhas: pd.DataFrame) -> np.ndarray:
    """Roda a floresta salva: média das 300 árvores (chance de a assinatura acabar em 60 dias)."""
    X = linhas[d.variaveis].to_numpy(float)
    return np.mean([preve_arvore(t, X) for t in d.modelo["arvores"]], axis=0)


def explica(d: Dados, uid: str, n: int = 5) -> pd.DataFrame:
    """Quanto o score muda se cada variável do assinante voltar à mediana da persona dele (as outras ficam iguais).

    Positivo: o valor do assinante puxa o risco para cima em relação a quem é parecido com ele."""
    linha = d.base.loc[[uid]]
    med = d.medianas.loc[linha.segmento.iloc[0]]
    # float: a mediana de uma coluna inteira pode ser x,5 (pandas 3 recusa gravar 300,5 numa coluna int64)
    trocas = pd.concat([linha[d.variaveis]] * len(d.variaveis), ignore_index=True).astype(float)
    for i, v in enumerate(d.variaveis):
        trocas.loc[i, v] = med[v]
    s0 = score(d, linha)[0]
    delta = s0 - score(d, trocas)
    t = pd.DataFrame({"variável": [d.modelo["nomes"][v] for v in d.variaveis],
                      "assinante": linha[d.variaveis].iloc[0].to_numpy(), "mediana da persona": med[d.variaveis].to_numpy(),
                      "efeito no score (p.p.)": 100 * delta})
    return t.reindex(t["efeito no score (p.p.)"].abs().sort_values(ascending=False, kind="stable").index).head(n).reset_index(drop=True)


def simula(d: Dados, uid: str, **mudancas) -> float:
    """Score do assinante com algumas variáveis trocadas e as demais iguais."""
    linha = d.base.loc[[uid]].copy()
    for v, x in mudancas.items():
        linha[v] = x
    return float(score(d, linha)[0])


def pct(s: float) -> str:
    return f"{100 * s:.1f}%".replace(".", ",")


def faixa(s: float) -> str:
    return "alto" if s >= 0.20 else "médio" if s >= 0.10 else "baixo"


def contexto(d: Dados, uid: str) -> dict:
    """Tudo o que o prompt usa: segmento, score, variáveis do cliente e a decisão de contato."""
    r = d.base.loc[uid]
    return {
        "segmento": r.segmento, "descricao_segmento": PERSONAS[r.segmento],
        "score_60d": round(float(r.score), 3), "faixa_de_risco": faixa(r.score),
        "plano": r.plano, "canal_de_contato": r.canal_contato, "oferta": r.oferta,
        "condicoes_da_oferta": OFERTAS.get(r.oferta, ""),
        "motivo_da_acao": re.sub(r"\s*\([A-Z]+\d+[^)]*\)", "", r.motivo),   # sem os IDs do decisoes.md
        "assinante": {ROTULOS[v]: (round(float(r[v]), 1) if v in ("treinos_semana", "km_treino") else int(round(r[v])))
                      for v in ROTULOS},
    }


def prompt(ctx: dict) -> str:
    return ("Escreva a mensagem de retenção para este assinante. Dados do sistema de retenção:\n\n"
            + json.dumps(ctx, ensure_ascii=False, indent=2))


@dataclass
class Mensagem:
    texto: dict
    tokens_entrada: int
    tokens_saida: int
    modelo: str
    alertas: list[str]

    @property
    def custo_rs(self) -> float:
        """Custo desta chamada, pelo preço do modelo que respondeu (zero num modelo :free)."""
        return custo_rs(self.modelo, self.tokens_entrada, self.tokens_saida)

    @property
    def custo_pago_rs(self) -> float | None:
        """Num modelo :free, o custo dos mesmos tokens na versão paga do modelo (escala real); senão None."""
        pago = PAGO.get(self.modelo)
        return custo_rs(pago, self.tokens_entrada, self.tokens_saida) if pago else None


def custo_rs(modelo: str, entrada: int, saida: int) -> float:
    if modelo not in PRECOS:
        raise KeyError(f"sem preço para o modelo {modelo}: acrescente em PRECOS (US$ por milhão de tokens)")
    pin, pout = PRECOS[modelo]
    return (entrada * pin + saida * pout) / 1e6 * CAMBIO


def revisa(texto: dict, ctx: dict) -> list[str]:
    """Checagens do briefing antes do envio; um alerta pede revisão humana."""
    corpo = " ".join(str(v) for k, v in texto.items() if k != "dados_usados").lower()
    alertas = [f"menciona {nome}" for nome, rx in PROIBIDAS.items() if re.search(rx, corpo)]
    # AP14: "sem desconto" (que o modelo copia da oferta) e "100% grátis" não são desconto
    sem_negacao = re.sub(r"\b(sem|nenhum)\s+desconto", "", corpo)
    if "cupom" not in ctx["oferta"] and re.search(DESCONTO, sem_negacao):
        alertas.append("fala de desconto sem cupom na oferta")
    limites = [("push_titulo", 40), ("push_texto", 120), ("email_assunto", 60)]
    alertas += [f"{k} passa de {n} caracteres" for k, n in limites if len(texto.get(k, "")) > n]
    palavras = len(texto.get("email_corpo", "").split())
    if not 40 <= palavras <= 140:
        alertas.append(f"e-mail com {palavras} palavras")
    if "cupom" in ctx["oferta"] and "30" not in corpo:
        alertas.append("a oferta tem cupom e o texto não cita os 30%")
    roteiro = texto.get("roteiro_cs", "").strip()
    if ctx["canal_de_contato"].startswith("CS"):
        if not roteiro:
            alertas.append("canal CS sem roteiro para o atendente")
        elif len(roteiro.split()) > 90:
            alertas.append(f"roteiro do CS com {len(roteiro.split())} palavras")
    elif roteiro:
        alertas.append("roteiro do CS em contato que não é por CS")
    return alertas


def tem_chave() -> bool:
    _carrega_env()
    return bool(os.environ.get("OPENROUTER_API_KEY") or os.environ.get("ANTHROPIC_API_KEY"))


def gera_mensagem(ctx: dict, cliente=None) -> Mensagem:
    """Chama o LLM com o briefing fixo (sistema) e o contexto do assinante; devolve o texto e o custo."""
    _carrega_env()
    if PROVEDOR == "openrouter" and cliente is None:
        return _gera_openrouter(ctx)
    import anthropic

    cliente = cliente or anthropic.Anthropic()
    pedido = dict(model=MODELO_IA, max_tokens=4000, system=SISTEMA,
                  messages=[{"role": "user", "content": prompt(ctx)}],
                  output_config={"effort": "low", "format": {"type": "json_schema", "schema": ESQUEMA}})
    try:   # se a resposta for recusada por segurança, a API tenta de novo num modelo de reserva
        r = cliente.beta.messages.create(**pedido, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    except anthropic.BadRequestError:
        r = cliente.messages.create(**pedido)
    if r.stop_reason == "refusal":
        raise RuntimeError("a IA recusou escrever esta mensagem; revise o contexto")
    if r.stop_reason == "max_tokens":
        raise RuntimeError("a resposta foi cortada pelo limite de tokens")
    texto = json.loads(next(b.text for b in r.content if b.type == "text"))
    u = r.usage
    entrada = u.input_tokens + (getattr(u, "cache_creation_input_tokens", 0) or 0) + (getattr(u, "cache_read_input_tokens", 0) or 0)
    return Mensagem(texto, entrada, u.output_tokens, r.model, revisa(texto, ctx))


def _gera_openrouter(ctx: dict) -> Mensagem:
    """OpenRouter (API no formato da OpenAI), com saída em JSON pelo mesmo esquema. Só biblioteca padrão."""
    import urllib.error
    import urllib.request

    corpo = {"model": MODELO_IA, "max_tokens": 4000,
             "messages": [{"role": "system", "content": SISTEMA}, {"role": "user", "content": prompt(ctx)}],
             "response_format": {"type": "json_schema",
                                 "json_schema": {"name": "mensagem_retencao", "strict": True, "schema": ESQUEMA}},
             "reasoning": {"effort": "low", "exclude": True}}
    pedido = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions", data=json.dumps(corpo).encode(), method="POST",
        headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}", "Content-Type": "application/json",
                 "X-Title": "Vitaliza retencao (prototipo MBA)"})
    try:
        with urllib.request.urlopen(pedido, timeout=120) as resp:
            r = json.load(resp)
    except urllib.error.HTTPError as e:
        detalhe = e.read().decode(errors="replace")[:300]
        motivo = {401: "chave recusada (confira OPENROUTER_API_KEY no .env)", 402: "sem crédito para este modelo",
                  429: "limite de requisições do modelo grátis; tente de novo em instantes"}.get(e.code, detalhe)
        raise RuntimeError(f"OpenRouter respondeu {e.code}: {motivo}") from None
    if "error" in r:
        raise RuntimeError(f"OpenRouter: {r['error'].get('message', r['error'])}")
    escolha = r["choices"][0]
    if escolha.get("finish_reason") == "length":
        raise RuntimeError("a resposta foi cortada pelo limite de tokens")
    conteudo = (escolha["message"].get("content") or "").strip()
    if conteudo.startswith("```"):                                   # alguns modelos embrulham o JSON em ```json
        conteudo = conteudo.strip("`").removeprefix("json").strip()
    try:
        texto = json.loads(conteudo)
    except json.JSONDecodeError:
        raise RuntimeError("a resposta veio fora do formato JSON; gere de novo") from None
    faltam = [k for k in ESQUEMA["required"] if k not in texto]
    if faltam:
        raise RuntimeError(f"a resposta veio sem {', '.join(faltam)}; gere de novo")
    u = r.get("usage", {})
    return Mensagem(texto, int(u.get("prompt_tokens", 0)), int(u.get("completion_tokens", 0)),
                    r.get("model") if r.get("model") in PRECOS else MODELO_IA, revisa(texto, ctx))


# Conta de custo da IA da planilha de ROI (`notebooks/roi_retencao.py`): entrada = caracteres de briefing + esquema +
# maior prompt dos exemplos ÷ 3,5, arredondado à dezena, + 100; saída = maior valor medido no app (B22); × 1,10 de
# reprocessamento (B15). A versão web (`exporta_web.py`) usa a mesma função.
SAIDA_TOKENS_ROI, REPROCESSO = 2232, 1.10
SEGUNDOS_MSG = 6          # tempo medido por mensagem no GLM 5.3 (AP13)


def tokens_entrada_roi(d: Dados) -> int:
    exemplos = [prompt(contexto(d, u)) for u in list(EXEMPLOS)[:2]]
    chars = len(SISTEMA) + len(json.dumps(ESQUEMA, ensure_ascii=False)) + max(map(len, exemplos))
    return int(-(-chars / 3.5 // 10) * 10) + 100


def custo_msg_roi(entrada: int) -> float:
    return (entrada * PRECO_ENTRADA + SAIDA_TOKENS_ROI * PRECO_SAIDA) * REPROCESSO / 1e6 * CAMBIO


def escala_ciclo(d: Dados, paralelas: int = 10) -> pd.DataFrame:
    """Mensagens do ciclo, custo de IA e tempo para gerar todas: mostra se o app aguenta a base inteira."""
    def br(x: float, casas: int = 2) -> str:
        return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    n = int((d.base.oferta != "nenhuma").sum())
    entrada = tokens_entrada_roi(d)
    roi = custo_msg_roi(entrada)
    linhas = [
        ("Mensagens no ciclo (todo contato com oferta)", br(n, 0)),
        ("Custo de IA na conta do ROI (Sonnet 5.5, B22)", f"R$ {br(n * roi)} · R$ {br(roi, 4)} por mensagem"),
    ]
    pago = PAGO.get(MODELO_IA)
    if pago:   # 360 tokens de saída: o maior medido no GLM 5.3 (AP13)
        linhas.append((f"Custo com {MODELO_IA}", "R$ 0,00 (plano grátis, limite diário)"))
        linhas.append((f"Custo na versão paga ({pago})",
                       f"R$ {br(n * custo_rs(pago, entrada, 360))} · R$ {br(custo_rs(pago, entrada, 360), 4)} por mensagem"))
    horas = n * SEGUNDOS_MSG / paralelas / 3600
    linhas.append((f"Tempo para gerar todas, {paralelas} chamadas em paralelo",
                   f"{br(horas, 1)} h, a {SEGUNDOS_MSG} s por mensagem (medido no GLM 5.3)"))
    return pd.DataFrame(linhas, columns=["item", "valor"])


def resumo_ciclo(d: Dados) -> pd.DataFrame:
    """Quantos assinantes caem em cada ação e oferta neste ciclo."""
    return (d.base.groupby(["acao", "segmento", "canal_contato", "oferta"]).size().rename("assinantes")
            .reset_index().sort_values(["acao", "assinantes"], ascending=[True, False]).reset_index(drop=True))
