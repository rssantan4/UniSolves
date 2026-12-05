"""Verificação e leitura das evidências públicas da campanha do Crédito 2."""

import csv
import json
from collections import defaultdict
from hashlib import sha256
from itertools import product
from math import isclose, isfinite

import numpy as np

COMMIT = "97dd53c561566b3d6360d9b46ad83970c16221e5"
CAMPANHA = "coleta_unificada_20261104_v2"
GRADE_N = (256, 576, 1024, 2304, 4096)
GRADE_K = (2, 3, 4)
PONTOS = tuple(product(GRADE_N, GRADE_K))
IMAGENS = ("imagem_01", "imagem_02", "imagem_03")
VARIANTES = ("baseline", "unrolling")
COEF_T = ("alpha", "beta", "gamma", "delta")


def ler_json(caminho):
    return json.loads(caminho.read_text(encoding="utf-8"))


def ler_csv(caminho):
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        cabecalho = arquivo.readline()
        arquivo.seek(0)
        sep = ";" if ";" in cabecalho else ","
        leitor = csv.DictReader(arquivo, delimiter=sep)
        linhas = list(leitor)
        if not linhas or len(leitor.fieldnames) != len(set(leitor.fieldnames)):
            raise ValueError(f"CSV vazio ou com cabeçalho duplicado: {caminho.name}")
        if any(None in linha or None in linha.values() for linha in linhas):
            raise ValueError(f"CSV com linha incompleta ou colunas excedentes: {caminho.name}")
        return linhas


def numero(texto):
    valor = float(texto.replace(",", "."))
    if not isfinite(valor):
        raise ValueError(f"Número histórico não finito: {texto}")
    return valor


def ponto(linha):
    return int(linha["n"]), int(linha.get("k", linha.get("K")))


def indexar(linhas, chave, esperadas, origem):
    por_chave = {}
    for linha in linhas:
        idx = chave(linha)
        if idx in por_chave:
            raise ValueError(f"Registro duplicado em {origem}: {idx}")
        por_chave[idx] = linha
    if por_chave.keys() != set(esperadas):
        raise ValueError(f"Grade incompleta ou inesperada em {origem}")
    return por_chave


def conferir_quase(esperado, valor, campo):
    if not isclose(esperado, valor, rel_tol=1e-9, abs_tol=1e-12):
        raise ValueError(f"Divergência histórica em {campo}: {valor} vs. {esperado}")


def garantir(condicao, mensagem):
    if not condicao:
        raise ValueError(mensagem)


def validar_manifesto(raiz):
    manifesto = ler_json(raiz / "manifesto.json")
    garantir(manifesto["commit"] == COMMIT, "Commit da campanha histórica inesperado")
    garantir(manifesto["diretorio_publicado"].endswith(f"/{CAMPANHA}"), "Campanha inesperada")
    esperados = {
        "protocolo.json", "homologacao.json", "resumo_execucao.json",
        "tempos_brutos.csv", "resultados_foca_aluno.csv", "convergencia.csv", "comparacao.csv",
    }
    esperados.update(f"{im}/convergencia.csv" for im in IMAGENS)
    esperados.update(f"{im}/{versao}/ajuste.json" for im, versao in product(IMAGENS, VARIANTES))
    garantir(manifesto["arquivos"].keys() == esperados, "Inventário de evidências incompleto")
    for rel, hash_esperado in manifesto["arquivos"].items():
        hash_atual = sha256((raiz / rel).read_bytes()).hexdigest()
        garantir(hash_atual == hash_esperado, f"SHA-256 divergente: {rel}")
    return manifesto


def chave_serie(linha):
    return (linha["imagem_id"], linha["variante"], *ponto(linha))


def validar_amostras(linhas, series, repeticoes):
    por_serie = defaultdict(dict)
    for linha in linhas:
        chave = chave_serie(linha)
        rep = int(linha["repeticao"])
        ordem = (rep + VARIANTES.index(chave[1])) % 2
        tempo = numero(linha["tempo"])
        garantir(tempo > 0 and int(linha["ordem"]) == ordem, f"Amostra inválida: {chave}/{rep}")
        garantir(rep not in por_serie[chave], f"Amostra duplicada: {chave}/{rep}")
        por_serie[chave][rep] = tempo
    garantir(por_serie.keys() == series.keys(), "Grade dos tempos brutos divergente")
    for chave, amostras in por_serie.items():
        garantir(amostras.keys() == set(range(repeticoes)), f"Série bruta incompleta: {chave}")
        bruto = np.array(list(amostras.values()))
        p05, p95 = np.quantile(bruto, [0.05, 0.95])
        filtrado = bruto[(bruto >= p05) & (bruto <= p95)]
        media = float(filtrado.mean())
        desvio = float(filtrado.std(ddof=1))
        linha = series[chave]
        garantir(int(linha["contagem_bruta"]) == repeticoes, f"R divergente: {chave}")
        garantir(int(linha["contagem_valida"]) == len(filtrado), f"Filtro divergente: {chave}")
        for campo, valor in {
            "p05": p05, "p95": p95, "tempo_medio": media, "desvio": desvio, "CV": desvio / media,
        }.items():
            conferir_quase(float(valor), numero(linha[campo]), f"{chave}/{campo}")
        garantir(
            linha["homologada"] == "True" and linha["integridade"] == "True"
            and linha["status"] == "HOMOLOGADA" and desvio / media < 0.15,
            f"Série não homologada: {chave}",
        )


def validar_convergencia(raiz, series):
    historico = indexar(ler_csv(raiz / "convergencia.csv"), chave_serie, series, "convergência global")
    for imagem in IMAGENS:
        individual = indexar(
            ler_csv(raiz / imagem / "convergencia.csv"),
            lambda l: (l["variante"], *ponto(l)),
            ((v, *p) for v, p in product(VARIANTES, PONTOS)),
            f"convergência {imagem}",
        )
        for p in PONTOS:
            for campo in ("I", "delta_final", "convergiu"):
                valores = []
                for v in VARIANTES:
                    k = imagem, v, *p
                    valor = individual[v, *p][campo]
                    for outra_fonte in (historico, series):
                        outro = outra_fonte[k][campo]
                        if campo == "delta_final":
                            conferir_quase(numero(valor), numero(outro), f"{k}/{campo}")
                        else:
                            garantir(outro == valor, f"Registro de convergência divergente: {k}/{campo}")
                    valores.append(valor)
                garantir(valores[0] == valores[1], f"Trajetórias finais divergentes: {imagem}/{p}")
            linha = historico[imagem, "baseline", *p]
            garantir(
                linha["convergiu"] == "True" and 1 <= int(linha["I"]) <= 100
                and 0 <= numero(linha["delta_final"]) < 0.01,
                f"Convergência incompatível com o protocolo: {imagem}/{p}",
            )
    return historico


def validar_comparacoes(raiz, series, convergencia):
    pares = indexar(
        ler_csv(raiz / "comparacao.csv"),
        lambda l: (l["imagem_id"], *ponto(l)),
        ((im, *p) for im, p in product(IMAGENS, PONTOS)),
        "comparações",
    )
    for (im, n, k), par in pares.items():
        base, missao = (numero(series[im, v, n, k]["tempo_medio"]) for v in VARIANTES)
        for campo, valor in {
            "tempo_medio_baseline": base,
            "tempo_medio_unrolling": missao,
            "diferenca_segundos": base - missao,
            "speedup": base / missao,
            "reducao_percentual": 100 * (1 - missao / base),
        }.items():
            conferir_quase(valor, numero(par[campo]), f"{im}/{n}/{k}/{campo}")
        for v in VARIANTES:
            garantir(par[f"I_{v}"] == convergencia[im, v, n, k]["I"], f"I divergente: {im}/{n}/{k}")
        garantir(par["comparacao_homologada"] == "True" and base > missao, "Par não homologado")
    return pares


def validar_ajuste(caminho, linhas):
    ajuste = ler_json(caminho)
    garantir(
        ajuste["todas_homologadas"] is True and ajuste["series_ajuste"] == len(PONTOS)
        and ajuste["posto"] == 4 and ajuste["modelo"] == "alpha*n*K + beta*n + gamma*K + delta",
        "Ajuste histórico incompatível com malha homologada",
    )
    coefs = ajuste["coeficientes"]
    garantir(
        coefs.keys() == set(COEF_T) and all(isfinite(v) for v in coefs.values()),
        "Ajuste histórico incompleto ou não finito",
    )
    n, k = np.array(PONTOS).T
    matriz = np.column_stack([n * k, n, k, np.ones(len(n))])
    previsto = matriz @ [coefs[c] for c in COEF_T]
    medido = np.array([numero(l["tempo_medio"]) for l in linhas])
    residuo = medido - previsto
    for l, t, r in zip(linhas, previsto, residuo, strict=True):
        conferir_quase(float(t), numero(l["tempo_predito"]), "tempo previsto")
        conferir_quase(float(r), numero(l["residuo"]), "resíduo histórico")
    # Posto completo e resíduo ortogonal caracterizam a solução única de MQO.
    ortogonalidade = (matriz / np.linalg.norm(matriz, axis=0)).T @ residuo
    garantir(np.linalg.matrix_rank(matriz) == 4, "Desenho histórico com posto deficiente")
    garantir(np.allclose(ortogonalidade, 0, atol=1e-12), "Resíduo não ortogonal à base de MQO")
    conferir_quase(float(np.sqrt(np.mean(residuo**2))), ajuste["rmse"], "RMSE histórico")
    conferir_quase(float(np.mean(np.abs(residuo / medido))), ajuste["mape"], "MAPE histórico")
    r2 = 1 - np.sum(residuo**2) / np.sum((medido - medido.mean())**2)
    conferir_quase(float(r2), ajuste["r2"], "R² histórico")
    return ajuste


def carregar_campanha(raiz):
    manifesto = validar_manifesto(raiz)
    protocolo = ler_json(raiz / "protocolo.json")
    garantir(
        protocolo["versao"] == "unificada_v2" and protocolo["modo"] == "coleta"
        and protocolo["R"] == 30 and protocolo["seed"] == 42
        and protocolo["m"] == 2.0 and protocolo["epsilon"] == 0.01
        and protocolo["max_iter"] == 100 and protocolo["desvio_ddof"] == 1
        and protocolo["cv_limite_estrito"] == 0.15
        and tuple(x**2 for x in protocolo["lados"]) == GRADE_N
        and tuple(protocolo["K"]) == GRADE_K
        and tuple(x["id"] for x in protocolo["imagens"]) == IMAGENS,
        "Protocolo incompatível com o Crédito 2 homologado",
    )
    brutos = ler_csv(raiz / "tempos_brutos.csv")
    esperadas = ((im, v, *p) for im, v, p in product(IMAGENS, VARIANTES, PONTOS))
    series = indexar(ler_csv(raiz / "resultados_foca_aluno.csv"), chave_serie, esperadas, "séries")
    validar_amostras(brutos, series, protocolo["R"])
    cv_max = max(numero(linha["CV"]) for linha in series.values())
    homologacao = ler_json(raiz / "homologacao.json")
    garantir(
        homologacao["todas_homologadas"] is True and homologacao["reprovadas"] == 0
        and homologacao["series"] == homologacao["aprovadas"] == len(series),
        "Resumo de homologação divergente",
    )
    conferir_quase(cv_max, homologacao["CV_maximo"], "CV máximo")
    convergencia = validar_convergencia(raiz, series)
    pares = validar_comparacoes(raiz, series, convergencia)
    ajustes = {
        (im, v): validar_ajuste(
            raiz / im / v / "ajuste.json",
            [series[im, v, *p] for p in PONTOS],
        )
        for im, v in product(IMAGENS, VARIANTES)
    }
    reducoes = [numero(p["reducao_percentual"]) / 100 for p in pares.values()]
    resumo = ler_json(raiz / "resumo_execucao.json")
    garantir(
        resumo["medicoes"] == len(brutos) and resumo["series"] == resumo["aprovadas"] == len(series)
        and resumo["reprovadas"] == resumo["perdas"] == 0
        and resumo["comparacoes"] == resumo["ganhos"] == len(pares),
        "Resumo de execução divergente dos registros de bancada",
    )
    conferir_quase(cv_max, resumo["CV_filtrado_maximo"], "CV máximo do resumo")
    conferir_quase(min(reducoes), resumo["reducao_min"] / 100, "redução mínima")
    conferir_quase(max(reducoes), resumo["reducao_max"] / 100, "redução máxima")
    metadados = {
        "campanha": CAMPANHA, "commit": manifesto["commit"],
        "medicoes": len(brutos), "series_homologadas": len(series),
        "cv_max": cv_max, "pares_com_ganho": len(pares), "ajustes": len(ajustes),
        "reducao_tempo_min": min(reducoes), "reducao_tempo_max": max(reducoes),
        "testes_historicos": resumo["testes"],
        "protocolo": {
            campo: protocolo[campo]
            for campo in ("R", "seed", "m", "epsilon", "max_iter", "filtro", "imagens")
        },
    }
    return series, convergencia, ajustes, metadados
