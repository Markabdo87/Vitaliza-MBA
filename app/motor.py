"""RASCUNHO DESCONTINUADO (15/12/2026). O app da entrega da semana 10 é `app/app.py` (Marimo, com `app/vitaliza.py` e
`notebooks/vitrine_app_ouro.py`, AP1–AP10) e a versão de navegador em `app/web/`. Este arquivo fica no repositório
como referência do PR #4 (decisões AW1–AW8, riscadas no decisoes.md): o corte do cupom (AW4, 482 pessoas), o câmbio
e os tokens (AW8) divergem do Board Deck. Não use os números daqui.

Motor do app de retenção: modelo, decisão, prompt e chamada à IA generativa. Sem interface.

`app_retencao.py` (Marimo) só desenha a tela e chama as funções daqui, que também rodam num script ou num teste.

  carrega()           lê o modelo (`floresta.pkl`) e a tabela do app (`app_clientes.csv`), gerados pelos notebooks
  pontua(X)           roda as 300 árvores e devolve o score (chance de a assinatura encerrar em 60 dias)
  com_persona(linha)  refaz persona e distâncias aos centros quando o usuário mexe numa variável (simulação)
  explica(linha)      quanto o score cai ou sobe ao trocar cada variável pela mediana da persona
  monta_prompt(...)   briefing de negócio + dados do cliente (AW7); nunca leva dado de saúde (B7)
  gera_mensagem(...)  chama a API da Anthropic e devolve textos, tokens e custo em R$
  confere_texto(...)  checa o texto contra o briefing: saúde, promessa, risco, oferta fora do plano
"""
import json
import os
import pickle
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "notebooks"))
from _floresta import preve_arvore  # noqa: E402
from _plano import CUSTO, POR_QUE, REGULARES, braco_teste, decide  # noqa: E402

OURO = RAIZ / "dados" / "3.ouro"
PERSONAS = ["Parados", "Irregulares", "Regulares ao ar livre", "Regulares em ambiente fechado", "Veteranos"]

# Modelo de IA (AW8): Sonnet 5.5 por padrão, como em H5; troca pela variável VITALIZA_MODELO.
MODELO_IA = os.environ.get("VITALIZA_MODELO", "claude-sonnet-5-5")
PRECO_USD_MTOK = {                         # tabela da Anthropic, US$ por milhão de tokens (entrada, saída)
    "claude-sonnet-5-5": (2.00, 10.00), "claude-opus-5-5": (4.00, 20.00), "claude-haiku-5-5": (0.10, 0.50)}
CAMBIO = 5.50                              # R$ por US$ (H5)

# Clientes do slide 4 do Board Deck ("Linha" = linha do scores_floresta.csv aberto como planilha, cabeçalho = 1)
EXEMPLOS_DECK = {"u_4ebb135e": "slide 4, linha 26.412 · R. ar livre · mensal · cupom",
                 "u_d73da443": "slide 4, linha 23.677 · R. fechado · mensal · sem cupom",
                 "u_c29dc8c1": "slide 4, linha 20.504 · Parados · anual · não contatar"}

# Variáveis mostradas e usadas no prompt (briefing do slide 5), com o nome na tela
NO_PROMPT = {"treinos_semana": "treinos por semana", "dias_sem_treino": "dias sem treinar",
             "tempo_casa_dias": "dias de assinatura", "pct_ar_livre": "% dos treinos ao ar livre",
             "dias_ate_renovar": "dias até a próxima renovação"}
EXPLICA = {**NO_PROMPT, "treinos_30d": "treinos em 30 dias", "tendencia_treino": "tendência de treino",
           "sessoes_app": "sessões no app por mês", "conexoes": "conexões recíprocas",
           "problemas_90d": "chamados + GPS falho em 90 dias", "recusas_180d": "recusas de cobrança em 180 dias",
           "pct_gps_falho": "% de treinos com GPS falho", "posts_90d": "posts em 90 dias"}


# --- dados e modelo ---------------------------------------------------------------------------------------------------
def carrega():
    """(modelo, clientes, corte do cupom). Para com mensagem clara se o ouro não foi gerado."""
    for arq in ("floresta.pkl", "app_clientes.csv"):
        if not (OURO / arq).exists():
            raise FileNotFoundError(f"falta dados/3.ouro/{arq}: rode o pipeline (README, seção 'Rodar') e "
                                    "notebooks/app_clientes.py")
    with open(OURO / "floresta.pkl", "rb") as f:
        modelo = pickle.load(f)
    clientes = pd.read_csv(OURO / "app_clientes.csv", keep_default_na=False,
                           dtype={"braco_teste": str, "canal_contato": str, "oferta": str})
    reg = clientes.segmento.isin(REGULARES) & (clientes.plano == "mensal")
    corte = float(np.quantile(clientes.loc[reg, "score"], 0.9))           # AW4
    return modelo, clientes, corte


def pontua(modelo, X):
    """Score de cada linha: média das árvores (mesma conta de `Floresta.preve`)."""
    X = np.asarray(pd.DataFrame(X)[modelo["variaveis"]], float)
    return np.mean([preve_arvore(t, X) for t in modelo["arvores"]], axis=0)


def com_persona(modelo, linha):
    """Refaz persona (p_*) e distâncias (dist_*) a partir de treinos, pausa, tempo de casa e % ao ar livre.

    Mesma conta de `_base_modelo.Personas.aplica`, com a padronização e os centros salvos no pkl."""
    p = modelo["personas"]
    x = np.array([np.log1p(linha["treinos_semana"]), np.log1p(linha["dias_sem_treino"]),
                  np.sqrt(linha["tempo_casa_dias"]), linha["pct_ar_livre"]], float)
    dist = np.linalg.norm((x - p["media"]) / p["desvio"] - p["centros"], axis=1)
    nome = p["nomes"][int(dist.argmin())] if linha["treinos_semana"] > 0 else "Parados"
    novo = dict(linha, persona=nome, **{f"dist_{i}": dist[i - 1] for i in range(1, 5)},
                **{f"p_{i}": int(n == nome) for i, n in enumerate(PERSONAS)})
    return novo


def explica(modelo, linha, medianas):
    """Variação do score ao trocar cada variável pela mediana da persona, uma de cada vez.

    Leitura: positivo = a variável, no valor do cliente, empurra o score para cima em relação a um cliente típico
    da persona. Não é causa: variáveis parecidas se substituem (J10)."""
    base = pontua(modelo, [linha])[0]
    linhas, nomes = [], []
    for v, nome in EXPLICA.items():
        if v in medianas and linha[v] != medianas[v]:
            linhas.append(dict(linha, **{v: medianas[v]}))
            nomes.append((v, nome))
    if not linhas:
        return pd.DataFrame(columns=["variável", "cliente", "mediana da persona", "efeito no score (p.p.)"])
    s = pontua(modelo, linhas)
    out = pd.DataFrame({"variável": [n for _, n in nomes], "cliente": [linha[v] for v, _ in nomes],
                        "mediana da persona": [medianas[v] for v, _ in nomes],
                        "efeito no score (p.p.)": 100 * (base - s)})
    return out.reindex(out["efeito no score (p.p.)"].abs().sort_values(ascending=False).index).reset_index(drop=True)


def br(x, casas=0):
    """Número no formato brasileiro: 1.234,56."""
    return f"{x:,.{casas}f}".replace(",", "#").replace(".", ",").replace("#", ".")


def faixa(score):
    """Faixa de risco para a tela e para o prompt (o número exato não vai para o texto do cliente)."""
    return "alto" if score >= 0.25 else "médio" if score >= 0.10 else "baixo"


# --- briefing e prompt (AW7) --------------------------------------------------------------------------------------------
SISTEMA = """Você escreve mensagens de retenção da Vitaliza, app brasileiro de assinatura para quem treina.

Tom Vitaliza: próximo, direto e animado, como um treinador que conhece a rotina da pessoa. Português do Brasil, \
segunda pessoa ("você"), frases curtas, no máximo um emoji por texto.

Regras do briefing, sem exceção:
1. Use os dados de treino do cliente para personalizar (ritmo, tipo de treino, tempo de casa), sem citar números \
de modelo, score, risco ou chance de sair.
2. Nunca fale de saúde, doença, peso, corpo, emagrecimento, dor ou lesão, e não prometa resultado físico.
3. Ofereça só a oferta indicada no pedido, com as condições exatas. Não invente desconto, prazo, brinde ou condição.
4. Não mencione cancelamento, renovação desligada nem que a pessoa pode sair.
5. Push: título com até 40 caracteres e texto com até 120. E-mail: assunto com até 60 caracteres e corpo com até \
600, terminando com uma chamada para abrir o app.
6. Não invente dado do cliente que não esteja no pedido."""

ANGULO = {      # rotina da persona (Y) e ângulo da mensagem (AW7)
    "Regulares ao ar livre": "treina com regularidade na rua (corrida, caminhada, pedal). Ângulo: um "
                             "objetivo novo de percurso, com progresso visível.",
    "Regulares em ambiente fechado": "treina com regularidade em casa ou na academia. Ângulo: variedade e um "
                                     "desafio com começo, meio e fim.",
    "Irregulares": "treina em surtos, com semanas paradas. Ângulo: um plano com metas pequenas, "
                   "que caiba na semana real da pessoa.",
}
OFERTA_TEXTO = {
    "desafio de 6 semanas": "Desafio de 6 semanas montado para a pessoa, sem custo.",
    "desafio de 6 semanas + 30% de desconto por 3 meses": "Desafio de 6 semanas montado para a pessoa, sem custo, "
        "e 30% de desconto na mensalidade por 3 meses (de R$ 39,90 para R$ 27,93).",
    "plano de treino personalizado": "Plano de treino personalizado pronto no app, sem custo.",
}
ESQUEMA = {"type": "object", "additionalProperties": False,
           "required": ["push_titulo", "push_texto", "email_assunto", "email_corpo"],
           "properties": {k: {"type": "string"} for k in ["push_titulo", "push_texto", "email_assunto", "email_corpo"]}}


def monta_prompt(c):
    """Pedido ao modelo com os dados do cliente `c` (dict). Só variáveis do briefing; nada de saúde (B7)."""
    meses = c["tempo_casa_dias"] / 30.4
    dados = {
        "segmento": c["segmento"], "perfil do segmento": ANGULO.get(c["segmento"], ""),
        "risco de sair em 60 dias (não citar)": f"{faixa(c['score'])} (score {c['score']:.2f})",
        "plano": c["plano"], "treinos por semana nas últimas 12 semanas": round(c["treinos_semana"], 1),
        "dias desde o último treino": int(c["dias_sem_treino"]),
        "tempo de assinatura": f"{meses:.0f} meses" if meses >= 1 else f"{int(c['tempo_casa_dias'])} dias",
        "% dos treinos ao ar livre": round(c["pct_ar_livre"]),
        "dias até a próxima renovação": int(c["dias_ate_renovar"]),
        "oferta (use exatamente esta)": OFERTA_TEXTO.get(c["oferta"], c["oferta"]), "canal": c["canal_contato"]}
    texto = "\n".join(f"- {k}: {v}" for k, v in dados.items())
    return f"Escreva o push e o e-mail para este assinante.\n\n{texto}"


# --- chamada à API ------------------------------------------------------------------------------------------------------
def custo_reais(modelo_ia, tokens_in, tokens_out):
    pin, pout = PRECO_USD_MTOK.get(modelo_ia, PRECO_USD_MTOK["claude-sonnet-5-5"])
    return (tokens_in * pin + tokens_out * pout) / 1e6 * CAMBIO


def tem_chave():
    """Há credencial? (ANTHROPIC_API_KEY no ambiente ou no .env da raiz, ou login do `ant auth login`)."""
    _le_env()
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
                or (Path.home() / ".config" / "anthropic").exists())


def _le_env():
    """Carrega o .env da raiz (fora do git) sem dependência extra; não sobrescreve o que já está no ambiente."""
    env = RAIZ / ".env"
    if env.exists():
        for ln in env.read_text().splitlines():
            if "=" in ln and not ln.lstrip().startswith("#"):
                k, v = ln.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def gera_mensagem(prompt, modelo_ia=MODELO_IA, cliente=None):
    """Chama a API e devolve dict: textos (push/e-mail), tokens, custo em R$, segundos, modelo usado ou erro."""
    import anthropic
    _le_env()
    cliente = cliente or anthropic.Anthropic()
    t0 = time.perf_counter()
    try:
        r = cliente.beta.messages.create(
            model=modelo_ia, max_tokens=1500, system=SISTEMA,
            messages=[{"role": "user", "content": prompt}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": ESQUEMA}},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    except anthropic.AuthenticationError:
        return {"erro": "Credencial recusada: confira a ANTHROPIC_API_KEY no .env ou rode `ant auth login`."}
    except anthropic.RateLimitError:
        return {"erro": "Limite de requisições da API atingido; tente de novo em alguns segundos."}
    except anthropic.APIStatusError as e:
        return {"erro": f"A API respondeu {e.status_code}: {e.message}"}
    except anthropic.APIConnectionError:
        return {"erro": "Sem conexão com a API da Anthropic."}
    seg = time.perf_counter() - t0
    usado = getattr(r, "model", modelo_ia)
    out = {"segundos": seg, "modelo": usado, "tokens_entrada": r.usage.input_tokens,
           "tokens_saida": r.usage.output_tokens,
           "custo_reais": custo_reais(usado, r.usage.input_tokens, r.usage.output_tokens)}
    if r.stop_reason == "refusal":
        return {**out, "erro": "O modelo recusou o pedido (stop_reason = refusal)."}
    texto = next((b.text for b in r.content if b.type == "text"), "")
    try:
        out["textos"] = json.loads(texto)
    except json.JSONDecodeError:
        return {**out, "erro": f"Resposta fora do formato esperado (stop_reason = {r.stop_reason})."}
    return out


# --- conferência do texto contra o briefing --------------------------------------------------------------------------
PROIBIDO = {
    "saúde ou corpo (B7)": r"sa[úu]de|doen|\bpeso\b|emagre|\bcorpo\b|\bdor\b|\bdores\b|les[ãa]o|diabet|colesterol",
    "promessa de resultado": r"garant|resultado certo|vai perder|vai ganhar|transforma",
    "cita risco, saída ou cancelamento": r"cancel|risco|score|sair da vitaliza|desligou|renova[çc][ãa]o desligada",
}
LIMITES = {"push_titulo": 40, "push_texto": 120, "email_assunto": 60, "email_corpo": 600}


def confere_texto(textos, oferta):
    """Lista de alertas (vazia = texto dentro do briefing)."""
    alertas = []
    tudo = " ".join(textos.values()).lower()
    for regra, padrao in PROIBIDO.items():
        achou = re.search(padrao, tudo)
        if achou:
            alertas.append(f"{regra}: \"{achou.group(0)}\"")
    for campo, lim in LIMITES.items():
        if len(textos.get(campo, "")) > lim:
            alertas.append(f"{campo} com {len(textos[campo])} caracteres (limite {lim})")
    tem_cupom = "30%" in oferta
    if re.search(r"\d+\s*%", tudo) and not tem_cupom:
        alertas.append("cita desconto, mas a oferta deste cliente não tem cupom")
    if tem_cupom and "30%" not in tudo:
        alertas.append("a oferta tem 30% de desconto, mas o texto não cita")
    return alertas


__all__ = ["carrega", "pontua", "com_persona", "explica", "faixa", "monta_prompt", "gera_mensagem", "confere_texto",
           "tem_chave", "custo_reais", "br", "decide", "braco_teste", "EXPLICA", "POR_QUE", "CUSTO", "EXEMPLOS_DECK", "NO_PROMPT", "MODELO_IA",
           "PRECO_USD_MTOK", "SISTEMA", "PERSONAS"]
