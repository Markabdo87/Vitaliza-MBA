"""Árvore de decisão e random forest escritas passo a passo, como nas aulas 6 e 8 de Tecnologia.

Nada aqui lê dado: o notebook `treino_floresta_ouro.py` entrega X (matriz) e y (0 = ficou, 1 = saiu).

  Aula 6, a árvore (CART)
    gini              impureza de um grupo: 1 − p(sai)² − p(fica)²
    melhor_divisao    testa um corte entre cada par de valores ordenados de cada variável sorteada e
                      fica com o de menor Gini ponderado: (nA/n)·Gini A + (nB/n)·Gini B
    cresce_arvore     repete a pergunta dentro de cada ramo, sem limite de profundidade; para quando o
                      grupo é puro, quando nenhum corte reduz o Gini ou quando um lado ficaria com
                      menos de `folha_min` assinantes
  Aula 8, a floresta (bagging + sorteio de variáveis)
    Floresta.treina   para cada árvore, sorteia n linhas com reposição entre as n do treino
                      (bootstrap) e, a cada pergunta, só `n_vars` das variáveis
    Floresta.preve    média das árvores
    Floresta.oob      para cada assinante do treino, média só das árvores que não o viram
                      (out-of-bag): previsão honesta sem gastar dados com um conjunto à parte

Por que assim: uma árvore funda erra pouco em média (viés baixo), mas muda muito de uma amostra para
outra (variância alta). A média de muitas árvores diferentes reduz a variância, que é o overfitting;
o viés continua o da árvore funda.

Uma variável binária (0/1) é o caso em que só existe um corte, 0,5. `confere_sklearn` treina o
RandomForestClassifier com os mesmos parâmetros para conferir esta implementação.
"""
import numpy as np
from joblib import Parallel, delayed

FOLHA = -1


def gini(saiu, n):
    """Impureza de um grupo de n assinantes com `saiu` saídas (aceita vetores)."""
    p = saiu / n
    return 1 - p ** 2 - (1 - p) ** 2


def cortes_da_variavel(x, y, folha_min):
    """Todos os cortes de uma variável: (cortes, Gini ponderado de cada um)."""
    ordem = np.argsort(x, kind="stable")
    xs, n = x[ordem], len(x)
    saiu_a = np.cumsum(y[ordem])[:-1]                  # saídas no ramo "x <= corte"
    n_a = np.arange(1, n)
    vale = (xs[1:] > xs[:-1]) & (n_a >= folha_min) & (n - n_a >= folha_min)
    if not vale.any():
        return np.empty(0), np.empty(0)
    n_a, saiu_a = n_a[vale], saiu_a[vale]
    n_b, saiu_b = n - n_a, y.sum() - saiu_a
    ponderado = n_a / n * gini(saiu_a, n_a) + n_b / n * gini(saiu_b, n_b)
    abaixo, acima = xs[:-1][vale], xs[1:][vale]
    meio = (abaixo + acima) / 2
    return np.where(meio < acima, meio, abaixo), ponderado          # valores vizinhos: a média arredonda para cima


def melhor_divisao(X, y, variaveis, folha_min):
    """(variável, corte, Gini ponderado) de menor Gini entre as variáveis dadas; None se não há corte."""
    melhor = None
    for j in variaveis:
        cortes, ponderado = cortes_da_variavel(X[:, j], y, folha_min)
        if len(cortes):
            i = int(np.argmin(ponderado))
            if melhor is None or ponderado[i] < melhor[2]:
                melhor = (int(j), float(cortes[i]), float(ponderado[i]))
    return melhor


def cresce_arvore(X, y, folha_min, n_vars, rng, prof_max=None):
    """Cresce uma árvore e a devolve como vetores: um nó por posição.

    variavel (−1 = folha), corte, sim/nao (nó de cada ramo; sim = x <= corte), p (fração que saiu),
    n, prof e queda (redução do Gini no nó × n, a base da importância das variáveis). `prof_max` só serve
    para a árvore rasa de comparação; a floresta não usa.
    """
    nos = []

    def novo(idx, prof):
        nos.append([FOLHA, 0.0, FOLHA, FOLHA, y[idx].mean(), len(idx), prof, 0.0])
        return len(nos) - 1

    pilha = [(novo(np.arange(len(y)), 0), np.arange(len(y)))]
    while pilha:
        no, idx = pilha.pop()
        impureza = gini(y[idx].sum(), len(idx))
        if impureza == 0 or len(idx) < 2 * folha_min or nos[no][6] == prof_max:
            continue
        # sorteio das variáveis desta pergunta; se nenhuma das sorteadas permite corte, as demais
        # são tentadas na ordem do sorteio
        ordem, div = rng.permutation(X.shape[1]), None
        Xn, yn = X[idx], y[idx]
        div = melhor_divisao(Xn, yn, ordem[:n_vars], folha_min)
        for j in ordem[n_vars:]:
            if div is not None:
                break
            div = melhor_divisao(Xn, yn, [j], folha_min)
        if div is None or impureza - div[2] <= 1e-12:
            continue
        j, corte, ponderado = div
        sim = Xn[:, j] <= corte
        prof = nos[no][6] + 1
        a, b = novo(idx[sim], prof), novo(idx[~sim], prof)
        nos[no][:4] = [j, corte, a, b]
        nos[no][7] = len(idx) * (impureza - ponderado)
        pilha += [(a, idx[sim]), (b, idx[~sim])]
    col = list(zip(*nos))
    return {"variavel": np.array(col[0], int), "corte": np.array(col[1], float),
            "sim": np.array(col[2], int), "nao": np.array(col[3], int), "p": np.array(col[4], float),
            "n": np.array(col[5], int), "prof": np.array(col[6], int), "queda": np.array(col[7], float)}


def preve_arvore(t, X):
    """Leva cada linha de X até a folha e devolve a fração que saiu nela."""
    no = np.zeros(len(X), int)
    andando = np.flatnonzero(t["variavel"][no] != FOLHA)
    while len(andando):
        k = no[andando]
        sim = X[andando, t["variavel"][k]] <= t["corte"][k]
        no[andando] = np.where(sim, t["sim"][k], t["nao"][k])
        andando = andando[t["variavel"][no[andando]] != FOLHA]
    return t["p"][no]


def _uma_arvore(X, y, folha_min, n_vars, semente):
    """Uma árvore da floresta: sorteia a amostra, cresce e prevê quem ficou de fora dela."""
    rng, n = np.random.default_rng(semente), len(y)
    linhas = rng.integers(0, n, n)                              # bootstrap: n sorteios com reposição
    t = cresce_arvore(X[linhas], y[linhas], folha_min, n_vars, rng)
    fora = np.ones(n, bool)
    fora[linhas] = False
    return t, fora, preve_arvore(t, X[fora])


class Floresta:
    def __init__(self, n_arvores=300, folha_min=20, n_vars=None, semente=0):
        self.n_arvores, self.folha_min, self.n_vars, self.semente = n_arvores, folha_min, n_vars, semente

    def treina(self, X, y):
        X, y = np.asarray(X, float), np.asarray(y, float)
        n, p = X.shape
        self.n_vars = self.n_vars or int(np.sqrt(p))            # aula 8: 2 de 6 variáveis
        # uma semente por árvore: o resultado é o mesmo com qualquer número de processos
        sementes = np.random.SeedSequence(self.semente).spawn(self.n_arvores)
        feitas = Parallel(n_jobs=-1)(delayed(_uma_arvore)(X, y, self.folha_min, self.n_vars, s) for s in sementes)
        self.arvores, queda = [], np.zeros(p)
        soma, votos = np.zeros(n), np.zeros(n)
        self.pct_na_amostra = []
        for t, fora, previsto in feitas:
            self.arvores.append(t)
            soma[fora] += previsto
            votos[fora] += 1
            self.pct_na_amostra.append(100 * (1 - fora.mean()))
            q = np.bincount(t["variavel"][t["variavel"] >= 0], t["queda"][t["variavel"] >= 0], p)
            if q.sum():                                         # árvore sem nenhum corte não entra
                queda += q / q.sum()
        self.oob = np.where(votos > 0, soma / np.maximum(votos, 1), np.nan)
        self.importancia = queda / queda.sum() if queda.sum() else queda
        return self

    def preve(self, X, ate=None):
        """Média das árvores (das `ate` primeiras, para ver a floresta crescer)."""
        X = np.asarray(X, float)
        return np.mean([preve_arvore(t, X) for t in self.arvores[:ate]], axis=0)


def confere_sklearn(X, y, Xt, floresta):
    """Previsão do RandomForestClassifier com os mesmos parâmetros, para comparar com a nossa."""
    from sklearn.ensemble import RandomForestClassifier
    m = RandomForestClassifier(floresta.n_arvores, min_samples_leaf=floresta.folha_min,
                               max_features=floresta.n_vars, random_state=floresta.semente, n_jobs=-1)
    return m.fit(np.asarray(X), np.asarray(y)).predict_proba(np.asarray(Xt))[:, 1]


def _teste_aula6():
    """A tabela de 10 contas da aula 6: Gini 0,48 e 'dias ativos <= 0,5' com ponderado 0,16."""
    dias = np.array([2, 1, 0, 0, 10, 1, 0, 0, 0, 7], float)
    saiu = np.array([0, 0, 1, 1, 0, 0, 0, 1, 1, 0], float)
    assert abs(gini(saiu.sum(), 10) - 0.48) < 1e-9
    v, corte, pond = melhor_divisao(dias[:, None], saiu, [0], 1)
    assert corte == 0.5 and abs(pond - 0.16) < 1e-9


_teste_aula6()
