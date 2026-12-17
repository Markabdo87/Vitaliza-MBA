import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="Vitaliza · risco e mensagem de retenção")


@app.cell
def _():
    import marimo as mo
    import pandas as pd

    import vitaliza as vz

    return mo, pd, vz


@app.cell
def _(mo, vz):
    try:
        d = vz.carrega()
        erro_dados = None
    except FileNotFoundError as _e:
        d, erro_dados = None, str(_e)
    mo.stop(d is None, mo.callout(mo.md(f"**Dados do ouro não encontrados.** {erro_dados}"), kind="danger"))
    return (d,)


@app.cell
def _(d, mo):
    b = d.base
    contatar = b.acao == "contatar"
    cards = mo.hstack([
        mo.stat(f"{len(b):,}".replace(",", "."), label="pagantes em 30/09/2026", caption="base do modelo"),
        mo.stat(f"{int(contatar.sum()):,}".replace(",", "."), label="contatar neste ciclo",
                caption="push + e-mail e CS"),
        mo.stat(f"{int((b.oferta == 'desafio + cupom 30% por 3 meses').sum())}", label="recebem cupom",
                caption=f"sorteio entre os {int(b.motivo.str.contains('B25').sum())} "
                        f"com score ≥ {b.corte_cupom.iloc[0]:.3f} (B25)"),
        mo.stat(f"{int((b.acao == 'testar').sum()):,}".replace(",", "."), label="em teste",
                caption=f"Irregulares: {int(((b.acao == 'testar') & (b.oferta != 'nenhuma')).sum())} contato · "
                        f"{int(((b.acao == 'testar') & (b.oferta == 'nenhuma')).sum())} controle"),
        mo.stat(f"{int((b.segmento == 'Parados').sum())}", label="não acordar", caption="Parados"),
    ], justify="space-between")
    mo.vstack([
        mo.md("# Vitaliza · quem vai sair e o que dizer\n"
              "Escolha um assinante: o app roda a **random forest** treinada em 31/07/2026, mostra a chance de a "
              "assinatura acabar até 29/11/2026, a ação do plano de retenção e escreve a mensagem com IA."),
        cards,
    ])
    return


@app.cell
def _(mo, vz):
    # o assinante em foco é o do último controle mexido (exemplo, busca ou linha da tabela)
    get_uid, set_uid = mo.state(next(iter(vz.EXEMPLOS)))
    return get_uid, set_uid


@app.cell
def _(d, mo, set_uid, vz):
    segmentos = ["Todos", *sorted(d.base.segmento.unique())]
    filtro = mo.ui.dropdown(segmentos, value="Regulares ao ar livre", label="Segmento")
    exemplo = mo.ui.dropdown({v: k for k, v in vz.EXEMPLOS.items()}, value=list(vz.EXEMPLOS.values())[0],
                             label="Exemplos do Board Deck", on_change=set_uid)
    busca = mo.ui.text(placeholder="u_4ebb135e", label="ou digite o user_id",
                       on_change=lambda v: set_uid(v.strip()) if v.strip() else None)
    return busca, exemplo, filtro


@app.cell
def _(d, filtro, mo, set_uid):
    vista = d.base if filtro.value == "Todos" else d.base[d.base.segmento == filtro.value]
    tabela = mo.ui.table(
        vista[["user_id", "segmento", "plano", "renovacao", "score", "acao", "oferta"]].head(500)
        .assign(score=lambda t: t.score.round(3)).reset_index(drop=True),
        selection="single", page_size=8, label="Os 500 maiores scores do segmento (clique para escolher)",
        on_change=lambda sel: set_uid(sel.iloc[0]["user_id"]) if len(sel) else None)
    return (tabela,)


@app.cell
def _(busca, d, exemplo, filtro, get_uid, mo, tabela):
    escolhido = get_uid()
    achou = escolhido in d.base.index
    mo.vstack([
        mo.md("## 1 · Escolha o assinante"),
        mo.hstack([exemplo, busca, filtro], justify="start", gap=2),
        tabela,
        mo.callout(mo.md(f"`{escolhido}` não está entre os pagantes de 30/09/2026."), kind="warn") if not achou
        else mo.md(f"Assinante escolhido: **`{escolhido}`**"),
    ])
    return achou, escolhido


@app.cell
def _(achou, d, escolhido, mo, vz):
    mo.stop(not achou)
    r = d.base.loc[escolhido]
    s = float(vz.score(d, d.base.loc[[escolhido]])[0])   # o modelo roda aqui, sobre as variáveis do assinante
    cor = {"contatar": "success", "testar": "info", "não contatar": "neutral"}[r.acao]
    ficha = mo.hstack([
        mo.stat(vz.pct(s), label="chance de sair em 60 dias",
                caption=f"risco {vz.faixa(s)} · maior que {r.pct_score:.0f}% da base"),
        mo.stat(r.segmento, label="persona", caption=vz.PERSONAS[r.segmento]),
        mo.stat(f"{r.plano} · {r.canal}", label="plano e pagamento",
                caption=f"renova em {int(r.dias_ate_renovar)} dias" + (" · cobrança recusada" if r.cobranca_recusada else "")),
    ], widths="equal")
    decisao = mo.callout(mo.md(f"**Ação: {r.acao}** · canal: {r.canal_contato} · oferta: **{r.oferta}**  \n{r.motivo}"),
                         kind=cor)
    mo.vstack([mo.md("## 2 · Risco e decisão"), ficha, decisao])
    return r, s


@app.cell
def _(d, escolhido, mo, r, vz):
    exp = vz.explica(d, escolhido)
    vars_cliente = {vz.ROTULOS[v]: f"{float(r[v]):.1f}".replace(".", ",").removesuffix(",0") for v in vz.ROTULOS}
    mo.vstack([
        mo.md("### O que puxa o score deste assinante\n"
              "Cada linha troca um valor do assinante pela mediana da persona dele e mede quanto o score muda, "
              "com o resto igual. Positivo: o valor dele aumenta o risco frente a quem é parecido com ele."),
        mo.ui.table(exp.assign(**{c: exp[c].map(lambda x: f"{x:.1f}".replace(".", ",")) for c in exp.columns[1:]}),
                    selection=None, show_download=False),
        mo.md("### Dados que entram no prompt"),
        mo.ui.table(vars_cliente, selection=None, show_download=False),
    ])
    return


@app.cell
def _(mo, r):
    # o limite cresce com o assinante (há quem tenha 62 treinos em 30 dias): o valor inicial é sempre o dele,
    # e a simulação sem mexer devolve o score original
    treinos = mo.ui.slider(0, max(40, int(r.treinos_30d)), value=int(r.treinos_30d),
                           label="treinos nos últimos 30 dias", show_value=True)
    sem_treino = mo.ui.slider(0, max(300, int(r.dias_sem_treino)), value=int(r.dias_sem_treino),
                              label="dias desde o último treino", show_value=True)
    return sem_treino, treinos


@app.cell
def _(d, escolhido, mo, s, sem_treino, treinos, vz):
    novo = vz.simula(d, escolhido, treinos_30d=treinos.value, dias_sem_treino=sem_treino.value)
    mo.vstack([
        mo.md("### Simulação: e se ele voltasse a treinar?\nMuda só estas duas variáveis; as outras 30 ficam iguais."),
        mo.hstack([treinos, sem_treino], justify="start", gap=2),
        mo.md(f"Score: **{vz.pct(s)} → {vz.pct(novo)}** ({f'{100 * (novo - s):+.1f}'.replace('.', ',')} p.p.)"),
    ])
    return


@app.cell
def _(d, escolhido, mo, r, vz):
    contexto = vz.contexto(d, escolhido)
    pode = r.oferta != "nenhuma"   # "não contatar" e o grupo de controle do teste não recebem mensagem
    chave = vz.tem_chave()
    gerar = mo.ui.run_button(label="Gerar mensagem com IA", disabled=not (pode and chave))
    avisos = []
    if not pode:
        avisos.append(mo.callout(mo.md(f"**Sem mensagem para este assinante.** {r.motivo}"), kind="neutral"))
    elif not chave:
        avisos.append(mo.callout(mo.md("**Falta a chave da IA.** Copie `.env.example` para `.env` na raiz do repositório, "
                                       "cole a sua chave em `OPENROUTER_API_KEY=` (grátis, openrouter.ai/keys) ou em "
                                       "`ANTHROPIC_API_KEY=` e abra o app de novo. Passo a passo: `app/README.md`, "
                                       "seção \"Gerar a mensagem com IA\"."),
                                 kind="warn"))
    mo.vstack([
        mo.md(f"## 3 · Mensagem de retenção\nModelo de IA: `{vz.MODELO_IA}` ({vz.PROVEDOR}). O briefing é fixo; "
              "o contexto do assinante muda a cada pedido."),
        mo.accordion({"Ver o prompt enviado (briefing + contexto)":
                      mo.md(f"**Briefing (sistema)**\n\n```\n{vz.SISTEMA}\n```\n\n**Contexto do assinante**\n\n"
                            f"```\n{vz.prompt(contexto)}\n```")}),
        *avisos,
        gerar,
    ])
    return contexto, gerar


@app.cell
def _(contexto, gerar, mo, vz):
    mo.stop(not gerar.value)
    with mo.status.spinner(title="Escrevendo a mensagem..."):
        try:
            msg, falha = vz.gera_mensagem(contexto), None
        except Exception as _e:  # mostra o erro na tela em vez de quebrar o app
            msg, falha = None, f"{type(_e).__name__}: {_e}"
    mo.stop(msg is None, mo.callout(mo.md(f"**A chamada à IA falhou.** {falha}"), kind="danger"))
    t = msg.texto

    def _rs(x, casas=4):
        return f"{x:.{casas}f}".replace(".", ",")

    partes = [
        mo.md(f"**Push**  \n**{t['push_titulo']}**  \n{t['push_texto']}"),
        mo.md(f"**E-mail**  \nAssunto: **{t['email_assunto']}**\n\n{t['email_corpo']}"),
    ]
    if t.get("roteiro_cs"):
        partes.append(mo.md(f"**Roteiro do CS**\n\n{t['roteiro_cs']}"))
    revisao = (mo.callout(mo.md("**Revisão humana antes do envio:** " + "; ".join(msg.alertas)), kind="warn")
               if msg.alertas else mo.callout(mo.md("Passou nas checagens do briefing."), kind="success"))
    mo.vstack([
        *partes,
        mo.md(f"Dados usados: {', '.join(t['dados_usados'])}"),
        revisao,
        mo.md(f"`{msg.modelo}` · {msg.tokens_entrada} tokens de entrada e {msg.tokens_saida} de saída · "
              f"custo desta mensagem: **R$ {_rs(msg.custo_rs)}**"
              + (f" (na versão paga do modelo: R$ {_rs(msg.custo_pago_rs)})" if msg.custo_pago_rs is not None else "")
              + f" · câmbio R$ {_rs(vz.CAMBIO, 2)}"),
    ])
    return


@app.cell
def _(mo):
    paralelas = mo.ui.slider(1, 50, value=10, label="chamadas à IA em paralelo", show_value=True)
    return (paralelas,)


@app.cell
def _(d, mo, paralelas, vz):
    mo.vstack([
        mo.md("## 4 · O ciclo inteiro\nQuantos assinantes caem em cada ação, pela mesma regra aplicada a todos."),
        mo.ui.table(vz.resumo_ciclo(d), selection=None, page_size=15),
        mo.md("**Escala:** quanto custa e quanto demora escrever a mensagem de todos os contatados do ciclo."),
        paralelas,
        mo.ui.table(vz.escala_ciclo(d, paralelas.value), selection=None, show_column_summaries=False),
    ])
    return


if __name__ == "__main__":
    app.run()
