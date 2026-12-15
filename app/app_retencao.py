# RASCUNHO DESCONTINUADO (15/12/2026). O app da entrega da semana 10 é `app/app.py` (Marimo, com `app/vitaliza.py` e
# `notebooks/vitrine_app_ouro.py`, AP1–AP10) e a versão de navegador em `app/web/`. Este arquivo fica no repositório
# como referência do PR #4 (decisões AW1–AW8, riscadas no decisoes.md): o corte do cupom (AW4, 482 pessoas), o câmbio
# e os tokens (AW8) divergem do Board Deck. Não use os números daqui.

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="Vitaliza · retenção")


@app.cell
def _():
    import sys
    from pathlib import Path

    import marimo as mo
    import numpy as np
    import pandas as pd

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import motor
    return mo, motor, np, pd


@app.cell
def _(mo, motor, np):
    modelo, clientes, corte = motor.carrega()
    _comuns = clientes[clientes.segmento != "Já desligou"]
    medianas = {p: _comuns[_comuns.persona == p][list(motor.EXPLICA)].median().to_dict() for p in motor.PERSONAS}
    medianas["Já desligou"] = clientes[clientes.segmento == "Já desligou"][list(motor.EXPLICA)].median().to_dict()
    n_msg = int(clientes.gera_mensagem.sum())
    mo.md(f"""
    # Vitaliza · app de retenção

    Entra um assinante, saem **o risco, a decisão e a mensagem**. O risco é o score da random forest
    (`dados/3.ouro/floresta.pkl`, decisões J1–J11): a chance de a assinatura encerrar até 29/11/2026, para os
    {motor.br(len(clientes))} pagantes ativos em 30/09/2026. A decisão segue o plano do Board Deck (B9–B12, regra em
    `notebooks/_plano.py`) e a mensagem é escrita pela IA generativa
    (`{motor.MODELO_IA}`) só para quem o plano manda contatar por push + e-mail: {motor.br(n_msg)} pessoas neste mês.
    Corte do cupom (10% de maior risco nos Regulares mensais): **{motor.br(corte, 3)}**.
    """)
    return clientes, corte, medianas, modelo, n_msg


@app.cell
def _(clientes, mo, motor, n_msg, pd):
    _ordem = {s: i for i, s in enumerate(["Parados", "Irregulares", "Regulares ao ar livre",
                                          "Regulares em ambiente fechado", "Veteranos", "Já desligou"])}
    _t = (clientes.groupby(["segmento", "acao"])
          .agg(assinantes=("user_id", "size"), score_medio=("score", "mean"),
               saidas_esperadas=("score", "sum"), custo_mes=("custo_mes", "sum"),
               mensagens_ia=("gera_mensagem", "sum"))
          .reset_index())
    _t = _t.sort_values(["segmento", "acao"], key=lambda s: s.map(_ordem) if s.name == "segmento" else s)
    _ia = n_msg * motor.custo_reais(motor.MODELO_IA, 900, 250)
    _tab = (_t.assign(score_medio=_t.score_medio.round(3), saidas_esperadas=_t.saidas_esperadas.round(0),
                      custo_mes=_t.custo_mes.round(2))
            .rename(columns={"acao": "decisão", "score_medio": "score médio", "saidas_esperadas": "saídas esperadas",
                             "custo_mes": "custo no mês (R$)", "mensagens_ia": "mensagens da IA"})
            .reset_index(drop=True))
    mo.vstack([
        mo.md("## 1 · O plano do mês para a base inteira"),
        mo.ui.table(_tab, selection=None, page_size=15),
        mo.hstack([
            mo.stat(f"R$ {motor.br(clientes.custo_mes.sum())}", label="canal + ofertas no mês"),
            mo.stat(f"R$ {motor.br(_ia, 2)}", label=f"IA para {motor.br(n_msg)} mensagens (estimado)"),
            mo.stat("R$ 40.000", label="orçamento de CRM (enunciado, §03)"),
        ], justify="start"),
        mo.md("Saídas esperadas = soma dos scores. O custo de IA usa ~900 tokens de entrada e ~250 de saída por "
              "mensagem, pela tabela de preço do modelo; o valor medido aparece quando você gera uma mensagem."),
    ])
    return


@app.cell
def _(mo, motor):
    escolha_grupo = mo.ui.dropdown(
        options=["Exemplos do Board Deck", *motor.PERSONAS, "Já desligou", "Lista de cobrança recusada"],
        value="Exemplos do Board Deck", label="Grupo")
    busca = mo.ui.text(placeholder="ou cole um user_id", label="")
    mo.vstack([mo.md("## 2 · Um assinante"), mo.hstack([escolha_grupo, busca], justify="start")])
    return busca, escolha_grupo


@app.cell
def _(clientes, escolha_grupo, mo, motor):
    _g = escolha_grupo.value
    if _g == "Exemplos do Board Deck":
        _rot = {u: f"{u} · {rot}" for u, rot in motor.EXEMPLOS_DECK.items()}
    else:
        _sub = (clientes[clientes.lista_cobranca == 1] if _g == "Lista de cobrança recusada"
                else clientes[clientes.segmento == _g]).head(200)
        _rot = {r.user_id: f"{r.user_id} · {r.plano} · score {motor.br(r.score, 3)} · {r.acao}"
                for r in _sub.itertuples()}
    escolha_cliente = mo.ui.dropdown(options={v: k for k, v in _rot.items()}, value=next(iter(_rot.values())),
                                     label="Assinante (maior score primeiro)")
    escolha_cliente
    return (escolha_cliente,)


@app.cell
def _(busca, clientes, escolha_cliente, mo, motor):
    _id = busca.value.strip() or escolha_cliente.value
    mo.stop(_id not in set(clientes.user_id), mo.callout(mo.md(f"`{_id}` não é pagante ativo em 30/09/2026."),
                                                          kind="warn"))
    cliente = clientes[clientes.user_id == _id].iloc[0].to_dict()
    _cor = {"alto": "danger", "médio": "warn", "baixo": "success"}[motor.faixa(cliente["score"])]
    _avisos = []
    if cliente["lista_cobranca"]:
        _avisos.append(mo.callout(mo.md("**Lista de cobrança recusada** (Y5): teve recusa em 180 dias. O problema "
                                        "pode ser o meio de pagamento, não a vontade de sair."), kind="info"))
    mo.vstack([
        mo.hstack([
            mo.stat(motor.br(cliente["score"], 3), label="score: chance de encerrar até 29/11",
                    caption=f"risco {motor.faixa(cliente['score'])}"),
            mo.stat(cliente["segmento"], label="segmento"),
            mo.stat(cliente["plano"], label=f"plano · {cliente['canal']}"),
            mo.stat(cliente["acao"], label="decisão do plano"),
        ], justify="start"),
        mo.callout(mo.md(f"**Por quê:** {motor.POR_QUE[cliente['acao']]}"
                         + (f"  \n**Oferta:** {cliente['oferta']} · **canal:** {cliente['canal_contato']} · "
                            f"**custo:** R$ {motor.br(cliente['custo_mes'], 2)}" if cliente["oferta"] else "")),
                   kind=_cor),
        *_avisos,
    ])
    return (cliente,)


@app.cell
def _(cliente, medianas, mo, modelo, motor):
    _med = medianas[cliente["segmento"] if cliente["segmento"] == "Já desligou" else cliente["persona"]]
    _ex = motor.explica(modelo, cliente, _med).round(2)
    mo.vstack([
        mo.md("### O que pesa no score deste assinante"),
        mo.md("Cada linha troca **uma** variável pelo valor típico (mediana) da persona e mede quanto o score muda. "
              "Positivo = o valor do cliente puxa o risco para cima. É leitura do modelo, não causa: variáveis "
              "parecidas se substituem (J10)."),
        mo.ui.table(_ex.head(8), selection=None),
    ])
    return


@app.cell
def _(cliente, mo):
    sim_treinos = mo.ui.slider(0, 10, step=0.1, value=round(min(cliente["treinos_semana"], 10), 1),
                               label="treinos por semana", show_value=True)
    sim_pausa = mo.ui.slider(0, 120, step=1, value=int(min(cliente["dias_sem_treino"], 120)),
                             label="dias sem treinar", show_value=True)
    sim_renova = mo.ui.slider(0, 365, step=1, value=int(cliente["dias_ate_renovar"]),
                              label="dias até renovar", show_value=True)
    mo.vstack([mo.md("### Simulação: e se o comportamento mudasse?"),
               mo.hstack([sim_treinos, sim_pausa, sim_renova], justify="start")])
    return sim_pausa, sim_renova, sim_treinos


@app.cell
def _(cliente, corte, mo, modelo, motor, sim_pausa, sim_renova, sim_treinos):
    _inicio = {"treinos_semana": round(min(cliente["treinos_semana"], 10), 1),
               "dias_sem_treino": int(min(cliente["dias_sem_treino"], 120)),
               "dias_ate_renovar": int(cliente["dias_ate_renovar"])}
    _mexeu = {v: x for v, x in zip(_inicio, [sim_treinos.value, sim_pausa.value, sim_renova.value])
              if x != _inicio[v]}                       # slider parado = valor exato do cliente, sem arredondar
    _novo = dict(cliente, **_mexeu)
    _novo = motor.com_persona(modelo, _novo)
    _s = motor.pontua(modelo, [_novo])[0]
    _seg = cliente["segmento"] if cliente["segmento"] == "Já desligou" else _novo["persona"]
    _acao = motor.decide(_seg, cliente["plano"], _s, corte, motor.braco_teste(cliente["user_id"]),
                         cliente["fila_cs"])[0]
    mo.vstack([
        mo.hstack([mo.stat(motor.br(_s, 3), label="score simulado",
                           caption=("+" if _s >= cliente["score"] else "") + motor.br(100 * (_s - cliente["score"]), 1)
                           + " p.p. contra o atual"),
                   mo.stat(_seg, label="segmento simulado"), mo.stat(_acao, label="decisão simulada")],
                  justify="start"),
        mo.md("O modelo roda de novo com as 300 árvores; persona e distâncias aos centros são recalculadas. As "
              "outras variáveis ficam paradas (treinos em 30 dias, sessões…), então a simulação mostra a leitura do "
              "modelo, não o efeito garantido de uma mudança real."),
    ])
    return


@app.cell
def _(cliente, mo, motor):
    prompt = motor.monta_prompt(cliente)
    _pode = bool(cliente["gera_mensagem"])
    gerar = mo.ui.run_button(label="Gerar mensagem com IA", disabled=not _pode)
    mo.vstack([
        mo.md("## 3 · Mensagem personalizada"),
        mo.md("O prompt leva segmento, score, treinos por semana, dias sem treino, tempo de casa, % ao ar livre, "
              "plano, dias até renovar e a oferta decidida (briefing do slide 5). Objetivo de saúde do cadastro "
              "não entra (B7)." if _pode else
              f"**Sem mensagem da IA para este assinante** ({cliente['acao']}): o plano não o contata por "
              "push + e-mail (AW6)."),
        mo.accordion({"Briefing (system prompt)": mo.md(f"```\n{motor.SISTEMA}\n```"),
                      "Dados do cliente (user prompt)": mo.md(f"```\n{prompt}\n```")}),
        gerar,
    ])
    return gerar, prompt


@app.cell
def _(cliente, gerar, mo, motor, prompt):
    mo.stop(not gerar.value)
    mo.stop(not motor.tem_chave(), mo.callout(mo.md(
        "Sem credencial da Anthropic nesta máquina. Rode `ant auth login` ou crie um `.env` na raiz com "
        "`ANTHROPIC_API_KEY=...` (o `.env` fica fora do git). O prompt acima é exatamente o que seria enviado."),
        kind="warn"))
    with mo.status.spinner(title=f"Escrevendo com {motor.MODELO_IA}…"):
        _r = motor.gera_mensagem(prompt)
    mo.stop("erro" in _r, mo.callout(mo.md(f"**Erro:** {_r.get('erro')}"), kind="danger"))
    _t = _r["textos"]
    _al = motor.confere_texto(_t, cliente["oferta"])
    mo.vstack([
        mo.hstack([
            mo.callout(mo.md(f"**Push**  \n**{_t['push_titulo']}**  \n{_t['push_texto']}"), kind="neutral"),
            mo.callout(mo.md(f"**E-mail** · {_t['email_assunto']}\n\n{_t['email_corpo']}"), kind="neutral"),
        ], widths=[1, 2]),
        mo.callout(mo.md("Conferência do briefing: " + ("tudo dentro." if not _al else "  \n".join(_al))),
                   kind="success" if not _al else "warn"),
        mo.md(f"{_r['modelo']} · {_r['tokens_entrada']} tokens de entrada, {_r['tokens_saida']} de saída · "
              f"R$ {motor.br(_r['custo_reais'], 4)} · {motor.br(_r['segundos'], 1)} s"),
    ])
    return


@app.cell
def _(mo):
    lote_n = mo.ui.number(start=1, stop=50, value=5, label="quantos (maior score primeiro)")
    lote_ir = mo.ui.run_button(label="Gerar em lote")
    mo.vstack([mo.md("## 4 · Em lote: viabilidade de escala"),
               mo.md("Gera as mensagens dos N contatos de maior score do mês e mede tempo e custo reais, para "
                     "projetar o mês inteiro."),
               mo.hstack([lote_n, lote_ir], justify="start")])
    return lote_ir, lote_n


@app.cell
def _(clientes, lote_ir, lote_n, mo, motor, n_msg, pd):
    mo.stop(not lote_ir.value)
    mo.stop(not motor.tem_chave(), mo.callout(mo.md("Sem credencial: veja a seção 3."), kind="warn"))
    _alvo = clientes[clientes.gera_mensagem == 1].head(int(lote_n.value))
    _linhas = []
    for _c in mo.status.progress_bar(_alvo.to_dict("records"), title="Gerando…"):
        _r = motor.gera_mensagem(motor.monta_prompt(_c))
        _t = _r.get("textos", {})
        _linhas.append({"user_id": _c["user_id"], "segmento": _c["segmento"], "score": round(_c["score"], 3),
                        "oferta": _c["oferta"], "push": f"{_t.get('push_titulo', '')} · {_t.get('push_texto', '')}",
                        "alertas": _r.get("erro") or "; ".join(motor.confere_texto(_t, _c["oferta"])) or "ok",
                        "custo_reais": _r.get("custo_reais", 0.0), "segundos": _r.get("segundos", 0.0)})
    _d = pd.DataFrame(_linhas)
    _medio, _seg = _d.custo_reais.mean(), _d.segundos.mean()
    mo.vstack([
        mo.ui.table(_d, selection=None),
        mo.md(f"Custo médio R$ {motor.br(_medio, 4)} por mensagem → **R$ {motor.br(_medio * n_msg, 2)} para as "
              f"{motor.br(n_msg)} mensagens do mês**; {motor.br(_seg, 1)} s por mensagem em série "
              f"({motor.br(_seg * n_msg / 3600, 1)} h no mês, menos com chamadas em paralelo ou com a Batch API, "
              "que custa metade)."),
    ])
    return


@app.cell
def _(mo):
    mo.md("""
    ## Limites que o app não esconde

    - **O score ordena melhor do que acerta.** AUC 0,925 na base toda, mas 0,68 nos mensais com renovação ligada
      (0,64 no teste separado no tempo): boa parte do acerto vem de quem já desligou a renovação (J6–J7).
    - **Recall no desafio, precisão no cupom.** O desafio custa R$ 0,01 e vai a todos os Regulares mensais; o
      cupom custa R$ 35,91 por falso positivo e fica só nos 10% de maior score (B10).
    - **Efeito medido só em push + e-mail** (campanha de 10/08). WhatsApp fica fora até um piloto com controle (B11).
    - **A mensagem não fala de saúde** nem usa o objetivo do cadastro (B7); a conferência do texto marca qualquer
      deslize, e a mensagem só sai depois dessa checagem.
    - Retreinar o modelo e refazer a tabela: `treino_floresta_ouro.py` e `app_clientes.py`; o app só lê o ouro.
    """)
    return


if __name__ == "__main__":
    app.run()
