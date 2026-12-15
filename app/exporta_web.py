"""Ouro -> dados/3.ouro/app_web/: modelo.json e clientes.json, os dados da versão HTML do app (`app/web/`).

A página roda a mesma floresta no navegador: as 300 árvores vão como vetores (variável, corte, ramo sim, ramo
não, fração que saiu na folha), com a padronização e os centros das personas. `clientes.json` tem uma linha por
pagante ativo em 30/09/2026 com as variáveis do modelo e a decisão de `app_clientes.csv`.

Os arquivos ficam em `dados/3.ouro/` (fora do git): têm uma linha por assinante, e `artefatos/` só guarda
agregados. Para publicar a página, a pasta vai junto com `app/web/index.html` e `app/web/motor.js`.

Uso: .venv/bin/python app/exporta_web.py  (depois de notebooks/app_clientes.py)
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "app"))
import motor  # noqa: E402

OURO = RAIZ / "dados" / "3.ouro"
SAIDA = OURO / "app_web"
SAIDA.mkdir(exist_ok=True)

modelo, clientes, corte = motor.carrega()
V = modelo["variaveis"]
arv = [{"v": t["variavel"].tolist(), "c": t["corte"].tolist(), "s": t["sim"].tolist(), "n": t["nao"].tolist(),
        "p": t["p"].tolist()} for t in modelo["arvores"]]
p = modelo["personas"]
modelo_js = {"variaveis": V, "arvores": arv, "corte_cupom": corte, "data_treino": str(modelo["data_treino"]),
             "personas": {"nomes": list(p["nomes"]), "media": p["media"].tolist(), "desvio": p["desvio"].tolist(),
                          "centros": p["centros"].tolist()}}
(SAIDA / "modelo.json").write_text(json.dumps(modelo_js, separators=(",", ":")))

cols = ["user_id", "segmento", "persona", "plano", "canal", "renovacao", "lista_cobranca", "score", "acao",
        "canal_contato", "oferta", "custo_mes", "gera_mensagem", "braco_teste", "fila_cs", "treinos_12s", *V]
def enxuto(x):
    """Número exato (repr do float, que volta igual no JavaScript): os cortes das árvores podem cair em cima do
    valor, então arredondar muda o score (conferido em app/web/confere.js). Inteiros sem ".0"."""
    if isinstance(x, (float, np.floating)):
        return int(x) if float(x).is_integer() else float(x)
    return x.item() if isinstance(x, np.generic) else x


clientes = clientes.assign(sorteio=clientes.user_id.map(motor.braco_teste))   # braço do teste para a simulação (AW5)
cols.append("sorteio")
linhas = [[enxuto(v) for v in r] for r in clientes[cols].itertuples(index=False)]
(SAIDA / "clientes.json").write_text(json.dumps({"colunas": cols, "linhas": linhas}, separators=(",", ":"),
                                                ensure_ascii=False))

# medianas por persona (e Já desligou), para a explicação do score
med = {s: clientes[(clientes.segmento != "Já desligou") & (clientes.persona == s)][list(motor.EXPLICA)].median().to_dict()
       for s in motor.PERSONAS}
med["Já desligou"] = clientes[clientes.segmento == "Já desligou"][list(motor.EXPLICA)].median().to_dict()
(SAIDA / "apoio.json").write_text(json.dumps({"medianas": med, "explica": motor.EXPLICA, "exemplos": motor.EXEMPLOS_DECK,
                                              "por_que": motor.POR_QUE, "sistema": motor.SISTEMA,
                                              "angulo": motor.ANGULO, "oferta_texto": motor.OFERTA_TEXTO,
                                              "preco": motor.PRECO_USD_MTOK[motor.MODELO_IA], "cambio": motor.CAMBIO},
                                             ensure_ascii=False))
# prompts do Python numa amostra, para app/web/confere.js conferir o montaPrompt do JavaScript
amostra = clientes.sample(300, random_state=3).to_dict("records")
(SAIDA / "prompts_python.json").write_text(json.dumps({r["user_id"]: motor.monta_prompt(r) for r in amostra},
                                                      ensure_ascii=False))
for f in sorted(SAIDA.iterdir()):
    print(f"{f.relative_to(RAIZ)}: {f.stat().st_size / 1e6:.1f} MB")
