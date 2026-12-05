"""Equivalência funcional e estrutural do desenrolamento da v3."""

import ast
import copy
from collections import Counter
from contextlib import redirect_stdout
import inspect
import io
from pathlib import Path
import random
import sys
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image
import pytest

from src import FCM_PURO_v3 as base
from src import fcm_missao as missao


RAIZ = Path(__file__).resolve().parents[1]


def imagem_rgb(tamanho, pixels):
    imagem = Image.new("RGB", tamanho)
    imagem.putdata(pixels)
    return imagem


def executar(modulo, imagem, k, *, amostras=None, observar=False, **parametros):
    fonte = Path(inspect.getsourcefile(modulo)).read_text(encoding="utf-8").splitlines()
    estado = random.Random(42)
    sorteios = iter(amostras) if amostras is not None else None
    sorteados = []
    linhas = Counter()
    distancias_substituidas = []
    mensagens = io.StringIO()
    funcao = modulo.fcm_processar_imagem

    def sortear():
        valor = next(sorteios) if sorteios is not None else estado.random()
        sorteados.append(valor)
        return valor

    def observar_linha(frame, evento, argumento):
        if frame.f_code is not funcao.__code__:
            return None
        if evento == "line":
            codigo = fonte[frame.f_lineno - 1].strip()
            linhas[codigo] += 1
            if codigo == "razao = distancias[j] / d_k":
                local = frame.f_locals
                if local["distancias"][local["k"]] == 0.0:
                    distancias_substituidas.append(local["d_k"])
        return observar_linha

    trace_anterior = sys.gettrace()
    try:
        if observar:
            sys.settrace(observar_linha)
        with patch.object(modulo, "random", SimpleNamespace(random=sortear)):
            with redirect_stdout(mensagens):
                centroides, pertinencias, saida = funcao(imagem, k, **parametros)
    finally:
        if observar:
            sys.settrace(trace_anterior)

    if sorteios is not None:
        assert list(sorteios) == []
    resultado = (
        centroides,
        pertinencias,
        saida.mode,
        saida.size,
        saida.tobytes(),
        mensagens.getvalue(),
        sorteados,
    )
    return resultado, linhas, distancias_substituidas


def comparar(imagem, k, **parametros):
    puro = executar(base, imagem, k, **parametros)
    desenrolado = executar(missao, imagem, k, **parametros)
    assert puro[0] == desenrolado[0]
    return puro, desenrolado


@pytest.mark.parametrize("k", [2, 3, 4])
@pytest.mark.parametrize("tipo", ["gradiente", "pseudoaleatoria", "monocromatica"])
def test_equivalencia_seed_42(k, tipo):
    rng = random.Random(83)
    pixels = {
        "gradiente": [(i * 7, i * 11, 255 - i * 9) for i in range(15)],
        "pseudoaleatoria": [tuple(rng.randrange(256) for _ in range(3)) for _ in range(15)],
        "monocromatica": [(10, 20, 30)] * 15,
    }
    puro, _ = comparar(imagem_rgb((5, 3), pixels[tipo]), k, max_iter=100)
    assert len(puro[0][1]) == 15
    assert len(puro[0][6]) == 15 * k


def test_limite_de_iteracoes_sem_convergencia_prematura():
    imagem = imagem_rgb((2, 1), [(3, 6, 9), (13, 26, 39)])
    for resultado, linhas, _ in comparar(imagem, 2, max_iter=3, epsilon=0, observar=True):
        assert linhas["U_nova = []"] == 3
        assert resultado[5] == ""


def test_protecao_soma_linha_nula():
    imagem = imagem_rgb((2, 1), [(3, 6, 9), (13, 26, 39)])
    puro, unrolling = comparar(imagem, 2, amostras=[0.0] * 4, max_iter=1, observar=True)
    for resultado, linhas, _ in (puro, unrolling):
        assert linhas["linha[j] = 1.0 / K"] == 4
        assert resultado[0] == [[8.0, 16.0, 24.0]] * 2
        assert resultado[1] == [[0.5, 0.5]] * 2
        assert resultado[4] == bytes([255, 0, 0] * 2)


def test_protecao_denominador_nulo_em_cada_canal():
    imagem = imagem_rgb((2, 1), [(6, 9, 12), (18, 21, 24)])
    resultados = comparar(imagem, 2, amostras=[1, 0, 1, 0], max_iter=1, observar=True)
    for resultado, linhas, _ in resultados:
        assert linhas["if denominador == 0.0:"] == 6
        assert linhas["centroide_j.append(0.0)"] == 3
        assert resultado[0] == [[12.0, 15.0, 18.0], [0.0, 0.0, 0.0]]


def test_distancia_nula_com_break_e_substituicao_de_outro_centroide():
    imagem = imagem_rgb((2, 1), [(0, 0, 0), (10, 0, 0)])
    resultados = comparar(imagem, 2, amostras=[1, 0, 0, 1], max_iter=2, observar=True)
    for resultado, linhas, substituicoes in resultados:
        assert linhas["linha_nova[j] = 1.0"] == 2
        assert linhas["linha_nova[k] = 0.0"] == 2
        assert substituicoes == [1e-10]
        assert resultado[1] == [[1.0, 0.0], [0.0, 1.0]]
        assert resultado[4] == bytes([255, 0, 0, 0, 255, 0])
        assert resultado[5] == "-> Convergiu na iteração 0!\n"


def test_colorizacao_indexa_paleta_com_modulo():
    imagem = imagem_rgb((1, 1), [(10, 20, 30)])
    puro, _ = comparar(imagem, 7, amostras=[0] * 6 + [1], max_iter=1)
    assert puro[0][1] == [[0.0] * 6 + [1.0]]
    assert puro[0][4] == bytes([255, 0, 0])


def test_imagem_rgb_vazia():
    puro, _ = comparar(Image.new("RGB", (0, 0)), 2, max_iter=1)
    assert puro[0][:5] == ([[0.0] * 3] * 2, [], "RGB", (0, 0), b"")


def test_baseline_e_variante_preservam_estrutura_fora_dos_tres_lacos():
    original = (RAIZ / "originais/FCM_PURO_v3.py").read_bytes()
    assert Path(base.__file__).read_bytes() == original

    class SubstituirCanal(ast.NodeTransformer):
        def __init__(self, canal):
            self.canal = canal

        def visit_Name(self, node):
            if node.id == "c" and isinstance(node.ctx, ast.Load):
                return ast.Constant(self.canal)
            return node

    class ExpandirRGB(ast.NodeTransformer):
        pontos = []

        def visit_For(self, node):
            if ast.unparse(node.target) != "c" or ast.unparse(node.iter) != "range(canais)":
                return self.generic_visit(node)
            assert node.orelse == []
            self.pontos.append(node.lineno)
            return [
                SubstituirCanal(canal).visit(copy.deepcopy(instrucao))
                for canal in (0, 1, 2)
                for instrucao in node.body
            ]

    expansao = ExpandirRGB()
    esperado = expansao.visit(ast.parse(original))
    assert expansao.pontos == [82, 86, 109]
    assert ast.dump(esperado) == ast.dump(ast.parse(Path(missao.__file__).read_bytes()))
