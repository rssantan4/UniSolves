"""Compara a versão configurada do gerador oficial ao fluxo automatizado."""

import ast
from pathlib import Path

import numpy as np
import pytest
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d import Axes3D

from experimentos import gerador_graficos_credito3_alunos as manual
from experimentos import gerador_graficos_credito3_antiteam as automatico
from experimentos import historico

RAIZ = Path(__file__).resolve().parents[1]
RESULTADOS = RAIZ / "resultados"
TOL = 1e-12


@pytest.fixture
def caso_i1():
    n = np.asarray(manual.GRADE_N_PADRAO)
    k = np.asarray(manual.GRADE_K_PADRAO)
    T = np.asarray(manual.TEMPOS_CREDITO2_PADRAO)
    I = manual.ITERACOES_PADRAO
    coefs, _, _ = manual.carregar_coeficientes_foca(None, I)
    return n, k, manual.processar_analise_comparativa(coefs, n, k, T, I)


def i1_unrolling(caminho):
    return [
        linha for linha in historico.ler_csv(caminho)
        if linha["imagem"] == "I1" and linha["versao"] == "unrolling"
    ]


def test_configuracao_literal_e_tabela3_conferem_com_auditor_e_fluxo_automatico(caso_i1):
    n, k, res = caso_i1
    codigo = ast.parse(Path(manual.__file__).read_text(encoding="utf-8"))
    atribuicoes = {
        stmt.targets[0].id: stmt.value
        for stmt in codigo.body
        if isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name)
    }
    for nome in ("COEF_MANUAIS", "TEMPOS_CREDITO2_PADRAO", "COEF_EXP_CREDITO2", "ITERACOES_PADRAO"):
        assert ast.literal_eval(atribuicoes[nome]) == getattr(manual, nome)
    audit = historico.ler_json(RESULTADOS / "foca_audit_resultado.json")
    dados = historico.ler_json(RESULTADOS / "analise_empirica.json")
    i1 = dados["imagens"]["I1"]
    resumo = i1["variantes"]["unrolling"]["I_fixo"]
    assert manual.COEF_MANUAIS == audit["coeficientes_f"]
    assert res["I"] == i1["I_referencia"] == 14
    assert n.tolist() == dados["grade"]["n"]
    assert k.tolist() == dados["grade"]["K"]
    assert res["c1"] == pytest.approx(dados["projecao"]["c1"], rel=0, abs=TOL)
    assert res["c0"] == pytest.approx(dados["projecao"]["c0"], rel=0, abs=TOL)
    for metrica in ("f_bar", "T_bar", "T_bar_ajustado"):
        assert res[metrica] == pytest.approx(resumo[metrica], rel=0, abs=TOL)
    assert np.mean(res["f_hat"]) == pytest.approx(1, rel=0, abs=TOL)
    assert np.mean(res["T_hat"]) == pytest.approx(1, rel=0, abs=TOL)

    grade = i1_unrolling(RESULTADOS / "grade_normalizada.csv")
    assert [historico.ponto(linha) for linha in grade] == list(historico.PONTOS)
    for chave_manual, chave_csv in (
        ("f_mat", "f_fixo"), ("T_mat", "T_medido_segundos"),
        ("f_hat", "f_hat_fixo"), ("T_hat", "T_hat"),
    ):
        esperada = np.array([float(linha[chave_csv]) for linha in grade])
        np.testing.assert_allclose(res[chave_manual].ravel(), esperada, rtol=0, atol=TOL)
    tabela = i1_unrolling(RESULTADOS / "tabela3_coeficientes.csv")
    colunas = ("teoria_projetada", "empirico_segundos", "teoria_normalizada", "empirico_normalizado")
    for linha, (termo, *valores) in zip(tabela, manual.linhas_tabela3(res), strict=True):
        assert linha["termo"] == termo
        np.testing.assert_allclose(valores, [float(linha[c]) for c in colunas], rtol=TOL, atol=1e-14)


def test_16_curvas_e_paineis_3d_e_residuos_conferem_celula_a_celula(caso_i1, monkeypatch, tmp_path):
    n, k, res = caso_i1
    grade = i1_unrolling(RESULTADOS / "grade_normalizada.csv")
    f, T, residuos = (
        np.array([float(linha[c]) for linha in grade]).reshape(len(n), len(k))
        for c in ("f_hat_fixo", "T_hat", "residuo_normalizado_fixo")
    )
    N, K = np.meshgrid(n, k, indexing="ij")
    figuras = {}
    chamadas_3d = {}
    salvar = Figure.savefig

    def capturar_figura(figura, nome, *args, **kwargs):
        figuras[Path(nome).name] = figura
        return salvar(figura, nome, *args, **kwargs)

    def espionar(metodo):
        original = getattr(Axes3D, metodo)

        def capturar(eixo, x, y, z, *args, **kwargs):
            chamadas_3d[metodo] = x, y, z
            return original(eixo, x, y, z, *args, **kwargs)

        monkeypatch.setattr(Axes3D, metodo, capturar)

    monkeypatch.setattr(Figure, "savefig", capturar_figura)
    for metodo in ("plot_surface", "plot_wireframe", "scatter"):
        espionar(metodo)

    manual.plotar_tres_graficos(n, k, res, f"{tmp_path}/")
    assert set(figuras) == set(automatico.FIGURAS)
    for nome in automatico.FIGURAS:
        assert (tmp_path / nome).stat().st_size > 0
    manual_figuras, manual_3d = figuras.copy(), chamadas_3d.copy()
    figuras.clear()
    chamadas_3d.clear()
    automatico.plotar_tres_graficos(
        tmp_path / "auto", "I1", "unrolling", res["I"], f, T,
        1.05 * max(f.max(), T.max()), max(np.abs(residuos).flat),
    )

    for renderizadas in (manual_figuras, figuras):
        for indice, x, teoria, empirico in ((0, n, f.T, T.T), (1, k, f, T)):
            linhas = renderizadas[automatico.FIGURAS[indice]].axes[0].lines
            curvas = [linha for linha in linhas if linha.get_linestyle() != ":"]
            y_esperados = [y for par in zip(teoria, empirico, strict=True) for y in par]
            for curva, y in zip(curvas, y_esperados, strict=True):
                np.testing.assert_array_equal(curva.get_xdata(), x)
                np.testing.assert_allclose(curva.get_ydata(), y, rtol=0, atol=TOL)
        eixo_3d, mapa, barra = renderizadas[automatico.FIGURAS[2]].axes
        assert r"\times 10^3" in eixo_3d.get_xlabel()
        assert barra.get_ylabel() == "Diferença adimensional"
        np.testing.assert_allclose(mapa.images[0].get_array(), residuos, rtol=0, atol=TOL)
        assert len(mapa.texts) == residuos.size
        for rotulo in mapa.texts:
            j, i = rotulo.get_position()
            assert float(rotulo.get_text().replace(",", ".")) == pytest.approx(residuos[i, j], abs=0.0005)
    for capturadas in (manual_3d, chamadas_3d):
        assert set(capturadas) == {"plot_surface", "plot_wireframe", "scatter"}
        for metodo, z_esperado in (("plot_surface", f), ("plot_wireframe", T), ("scatter", T)):
            x, y, z = capturadas[metodo]
            np.testing.assert_array_equal(x, N / 1000)
            np.testing.assert_array_equal(y, K)
            np.testing.assert_allclose(z, z_esperado, rtol=0, atol=TOL)


def test_entradas_explicitas_e_csv_historico(caso_i1, tmp_path):
    _, _, res = caso_i1
    with pytest.raises(FileNotFoundError):
        manual.carregar_coeficientes_foca(tmp_path / "ausente.json", res["I"])
    audit = RESULTADOS / "foca_audit_resultado.json"
    coefs, _, _ = manual.carregar_coeficientes_foca(audit, res["I"])
    assert coefs == manual.carregar_coeficientes_foca(None, res["I"])[0]

    compativel = RESULTADOS / "tempos_gerador_oficial_I1_unrolling.csv"
    _, _, T_csv = manual.carregar_tempos_csv(compativel)
    np.testing.assert_array_equal(T_csv, res["T_mat"])
    historico_csv = tmp_path / "medias_historicas.csv"
    texto = "n;k;tempo_medio\n" + "\n".join(
        f"{n};{k};{str(T_csv[i, j]).replace('.', ',')}"
        for i, n in enumerate(manual.GRADE_N_PADRAO)
        for j, k in enumerate(manual.GRADE_K_PADRAO)
    )
    historico_csv.write_text(texto, encoding="utf-8")
    _, _, T_historico = manual.carregar_tempos_csv(historico_csv)
    np.testing.assert_array_equal(T_historico, T_csv)
    historico_csv.write_text(texto.rsplit("\n", 1)[0], encoding="utf-8")
    with pytest.raises(ValueError, match="15 configurações"):
        manual.carregar_tempos_csv(historico_csv)
