"""Ouro -> dados/3.ouro/app_web/: os dados da versão HTML do app de retenção (`app/web/`), a mesma linha do app Marimo.

A página roda no navegador a mesma conta do app oficial (`app/app.py` + `app/vitaliza.py`), sobre a mesma base
(`vitrine_app.csv`, AP1–AP9), sem servidor Python (AP10):
  - `modelo.json`: as 300 árvores do `floresta.pkl` como vetores (variável, corte, ramo sim, ramo não, fração que
    saiu na folha), os nomes das variáveis, a padronização e os centros das personas e o corte do cupom;
  - `clientes.json`: uma linha por pagante ativo em 30/09/2026, com as variáveis do modelo e a decisão de
    `vitrine_app_ouro.py` (ação, canal, oferta, motivo), mais o sorteio do teste dos Irregulares (AP9) e a vaga no
    CS, para a simulação refazer a decisão;
  - `apoio.json`: briefing (`vitaliza.SISTEMA`), descrição das personas, condições das ofertas, rótulos, medianas
    por segmento (AP6), preço e câmbio (AP7, B14), custo das ofertas (enunciado §03) e tokens por mensagem (B20);
  - `python.json`: o prompt e a explicação do score feitos pelo Python numa amostra, para `app/web/confere.js`
    conferir o JavaScript.

Os arquivos ficam em `dados/3.ouro/` (fora do git): têm uma linha por assinante, e `artefatos/` só guarda agregados.
Para publicar a página, estes arquivos vão junto com `app/web/index.html` e `app/web/motor.js`.

Uso (a partir da raiz, depois de notebooks/vitrine_app_ouro.py):
    .venv/bin/python app/exporta_web.py
    node app/web/confere.js            # o JavaScript tem que dar o mesmo score, decisão, prompt e explicação
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "app"))
import vitaliza as vz  # noqa: E402

SAIDA = vz.OURO / "app_web"
SAIDA.mkdir(exist_ok=True)
PERSONAS = ["Parados", "Irregulares", "Regulares ao ar livre", "Regulares em ambiente fechado", "Veteranos"]  # p_0…p_4

# Custo por contato e por oferta (enunciado §03, os mesmos da planilha de ROI): e-mail R$ 0,01 (push sem custo),
# atendimento de CS R$ 18, cupom de 30% por 3 meses no mensal R$ 35,91
CUSTO_OFERTA = {"desafio de 6 semanas": 0.01, "desafio + cupom 30% por 3 meses": 0.01 + 35.91,
                "plano de treino personalizado": 0.01, "pausa de 60 dias": 18.0, "nenhuma": 0.0}
# Tokens por mensagem como na B20 (`roi_retencao.py`): caracteres de briefing + esquema + maior contexto dos exemplos
# ÷ 3,5, arredondado à dezena, + 100; saída de 600 tokens; × 1,10 de reprocessamento (B15)
SAIDA_TOKENS, REPROCESSO = 600, 1.10

d = vz.carrega()
m = d.modelo
V = d.variaveis
b = d.base.reset_index(drop=True)


def exato(x):
    """Número sem perda (repr do float, que volta igual no JavaScript): os cortes das árvores podem cair em cima do
    valor, e arredondar mudaria o score. Inteiros sem ".0"."""
    if isinstance(x, (float, np.floating)):
        return int(x) if float(x).is_integer() else float(x)
    return x.item() if isinstance(x, np.generic) else x


# --- modelo ----------------------------------------------------------------------------------------------------------
corte = float(b.corte_cupom.iloc[0])
p = m["personas"]
modelo_js = {
    "variaveis": V, "nomes": [m["nomes"][v] for v in V], "corte_cupom": corte, "data_treino": str(m["data_treino"]),
    "arvores": [{"v": t["variavel"].tolist(), "c": t["corte"].tolist(), "s": t["sim"].tolist(), "n": t["nao"].tolist(),
                 "p": t["p"].tolist()} for t in m["arvores"]],
    "personas": {"nomes": list(p["nomes"]), "media": p["media"].tolist(), "desvio": p["desvio"].tolist(),
                 "centros": p["centros"].tolist(), "ordem": PERSONAS},
}
(SAIDA / "modelo.json").write_text(json.dumps(modelo_js, separators=(",", ":")))

# --- assinantes --------------------------------------------------------------------------------------------------------
b["persona"] = [PERSONAS[i] for i in b[[f"p_{i}" for i in range(5)]].to_numpy().argmax(axis=1)]
b["sorteio"] = b.user_id.map(lambda u: int(int(hashlib.md5(u.encode()).hexdigest(), 16) % 2 == 0))   # AP9: 1 = contato
b["vaga_cs"] = (b.oferta == "pausa de 60 dias").astype(int)
cols = ["user_id", "segmento", "persona", "plano", "canal", "renovacao", "cobranca_recusada", "score", "acao",
        "canal_contato", "oferta", "motivo", "sorteio", "vaga_cs", *dict.fromkeys(vz.ROTULOS), *V]
cols = list(dict.fromkeys(cols))
linhas = [[exato(v) for v in r] for r in b[cols].itertuples(index=False)]
(SAIDA / "clientes.json").write_text(json.dumps({"colunas": cols, "linhas": linhas}, separators=(",", ":"),
                                                ensure_ascii=False))

# --- briefing, textos e custos -----------------------------------------------------------------------------------------
exemplos = [vz.prompt(vz.contexto(d, u)) for u in list(vz.EXEMPLOS)[:2]]
chars = len(vz.SISTEMA) + len(json.dumps(vz.ESQUEMA, ensure_ascii=False)) + max(map(len, exemplos))
entrada = int(-(-chars / 3.5 // 10) * 10) + 100                                 # =ROUNDUP(chars/3,5; -1) + 100
custo_msg = (entrada * vz.PRECO_ENTRADA + SAIDA_TOKENS * vz.PRECO_SAIDA) * REPROCESSO / 1e6 * vz.CAMBIO
apoio = {
    "sistema": vz.SISTEMA, "esquema": vz.ESQUEMA, "personas": vz.PERSONAS, "ofertas": vz.OFERTAS,
    "rotulos": vz.ROTULOS, "exemplos": vz.EXEMPLOS, "proibidas": vz.PROIBIDAS, "modelo_ia": vz.MODELO_IA,
    "medianas": {s: {v: exato(x) for v, x in r.items()} for s, r in d.medianas[V].iterrows()},
    "preco": [vz.PRECO_ENTRADA, vz.PRECO_SAIDA], "cambio": vz.CAMBIO, "custo_oferta": CUSTO_OFERTA,
    "tokens": {"entrada": entrada, "saida": SAIDA_TOKENS, "reprocesso": REPROCESSO, "custo_msg": custo_msg},
}
(SAIDA / "apoio.json").write_text(json.dumps(apoio, ensure_ascii=False))

# --- referência do Python para o confere.js ----------------------------------------------------------------------------
amostra = list(vz.EXEMPLOS) + b.user_id.sample(400, random_state=3).tolist()
ref = {}
for u in amostra:
    ex = vz.explica(d, u)
    ref[u] = {"prompt": vz.prompt(vz.contexto(d, u)),
              "explica": [[n, float(e)] for n, e in zip(ex["variável"], ex["efeito no score (p.p.)"])]}
(SAIDA / "python.json").write_text(json.dumps(ref, ensure_ascii=False))

print(f"custo de IA por mensagem (B20): {entrada} tokens de entrada, {SAIDA_TOKENS} de saída → R$ {custo_msg:.4f}")
for f in sorted(SAIDA.iterdir()):
    print(f"{f.relative_to(RAIZ)}: {f.stat().st_size / 1e6:.1f} MB")
