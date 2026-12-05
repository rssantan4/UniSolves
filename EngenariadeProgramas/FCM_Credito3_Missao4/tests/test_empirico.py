"""Regras de projeção, vínculo com fontes históricas e integração dos gráficos."""

import importlib.util
import shutil
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from experimentos import gerador_graficos_credito3_antiteam as gerador
from experimentos import historico

RAIZ = Path(__file__).resolve().parents[1]
EVIDENCIAS = RAIZ / "experimentos" / "evidencias_credito2"
RESULTADOS = RAIZ / "resultados"


def test_projecao_resolve_equacoes_normais_com_racionais():
    ks = (2, 3, 4)
    c1, c0 = gerador.reta_quadratica(ks)
    assert c1 == 6 and c0 == Fraction(-25, 3)
    residuos = [k**2 - c1 * k - c0 for k in ks]
    assert residuos == [Fraction(1, 3), Fraction(-2, 3), Fraction(1, 3)]
    assert sum(residuos) == 0
    assert sum(k * r for k, r in zip(ks, residuos, strict=True)) == 0
    coefs = dict(zip(gerador.COEF_F, (3, 8, 5, 2, 1), strict=True))
    assert gerador.projetar(coefs, c1, c0) == {"alpha": 26, "beta": -20, "gamma": 2, "delta": 1}


def test_normalizacao_preserva_razoes_e_media_unitaria():
    original = np.arange(1, 16).reshape((5, 3))
    media, norm = gerador.normalizar(original)
    assert media == 8
    assert norm.mean() == pytest.approx(1, rel=0, abs=1e-12)
    assert norm[4, 2] / norm[0, 0] == 15


@pytest.mark.parametrize("invalida", [
    np.zeros((5, 3)), np.ones((4, 3)), np.full((5, 3), np.inf), np.full((5, 3), np.nan),
])
def test_rejeita_superficie_invalida(invalida):
    with pytest.raises(ValueError, match="Superfície"):
        gerador.normalizar(invalida)


def test_rejeita_json_ausente_e_coeficientes_zerados(tmp_path):
    with pytest.raises(FileNotFoundError):
        gerador.ler_coeficientes(tmp_path / "ausente.json", tmp_path / "detalhes.json")
    zerados = dict.fromkeys(gerador.COEF_F, {"c_iter": 0, "c_fixo": 0})
    with pytest.raises(ValueError, match="zerados"):
        gerador.validar_coeficientes(zerados)


def test_importador_tempos_lida_com_formato_historico_ou_oficial(tmp_path):
    caminho = tmp_path / "hist.csv"
    caminho.write_text(
        "n;k;tempo_medio\n" + "".join(f"{n};{k};{i},5\n" for i, (n, k) in enumerate(historico.PONTOS, 1)),
        encoding="utf-8",
    )
    ns, ks, T = gerador.carregar_tempos_csv(caminho)
    assert list(ns) == list(historico.GRADE_N)
    assert list(ks) == list(historico.GRADE_K)
    assert T[0, 0] == 1.5 and T[-1, -1] == 15.5
    caminho.write_text("n,K,tempo_medio\n256,2,4.5\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Grade incompleta"):
        gerador.carregar_tempos_csv(caminho)
    with caminho.open("a", encoding="utf-8") as arq:
        arq.write("256,2,4.5\n")
    with pytest.raises(ValueError, match="duplicado"):
        gerador.carregar_tempos_csv(caminho)


def test_snapshot_2700_medicoes_90_series_45_pares_6_ajustes():
    series, convergencia, ajustes, meta = historico.carregar_campanha(EVIDENCIAS)
    assert len(series) == len(convergencia) == meta["series_homologadas"] == 90
    assert meta["medicoes"] == 2700 and meta["pares_com_ganho"] == 45
    assert meta["cv_max"] == pytest.approx(0.0139460104077582)
    assert len(ajustes) == 6
    for ajuste in ajustes.values():
        assert ajuste["coeficientes"]["beta"] < 0
        assert ajuste["coeficientes"]["gamma"] < 0


def test_manifesto_recusa_snapshot_alterado(tmp_path):
    snapshot = tmp_path / "historico"
    shutil.copytree(EVIDENCIAS, snapshot)
    with (snapshot / "convergencia.csv").open("ab") as arquivo:
        arquivo.write(b"\n")
    with pytest.raises(ValueError, match="SHA-256 divergente: convergencia.csv"):
        historico.validar_manifesto(snapshot)


def test_exportacoes_conferem_com_auditoria_historico_e_figuras():
    audit = RESULTADOS / "foca_audit_resultado.json"
    detalhe = RESULTADOS / "foca_audit_detalhes.json"
    coefs = gerador.ler_coeficientes(audit, detalhe)
    dados = historico.ler_json(RESULTADOS / "analise_empirica.json")
    grade = historico.ler_csv(RESULTADOS / "grade_normalizada.csv")
    tabela = historico.ler_csv(RESULTADOS / "tabela3_coeficientes.csv")
    ganhos = historico.ler_csv(RESULTADOS / "reducao_por_configuracao.csv")
    series, convergencia, ajustes, _ = historico.carregar_campanha(EVIDENCIAS)
    assert len(grade) == 90 and len(tabela) == 24 and len(ganhos) == 45
    assert [dados["imagens"][im]["I_referencia"] for im in ("I1", "I2", "I3")] == [14, 11, 10]
    for linha in grade:
        im, versao = linha["imagem"], linha["versao"]
        n, k = historico.ponto(linha)
        fonte = (dados["imagens"][im]["imagem_historica"], versao)
        ajuste = ajustes[fonte]["coeficientes"]
        registro = series[*fonte, n, k]
        t = historico.numero(registro["tempo_medio"])
        assert float(linha["T_medido_segundos"]) == t
        assert float(linha["T_ajustado_segundos"]) == pytest.approx(
            ajuste["alpha"] * n * k + ajuste["beta"] * n + ajuste["gamma"] * k + ajuste["delta"],
            abs=1e-12,
        )
        assert linha["I_efetivo"] == convergencia[*fonte, n, k]["I"]
        for regime in ("fixo", "efetivo"):
            iteracoes = int(linha[f"I_{regime}"])
            pesos = [n*k*k, n*k, n, k, 1]
            esperado = sum(
                peso * (coefs[versao][termo]["c_iter"] * iteracoes + coefs[versao][termo]["c_fixo"])
                for peso, termo in zip(pesos, gerador.COEF_F, strict=True)
            )
            resumo = dados["imagens"][im]["variantes"][versao][f"I_{regime}"]
            assert int(linha[f"f_{regime}"]) == esperado
            assert float(linha[f"residuo_normalizado_{regime}"]) == pytest.approx(
                esperado / resumo["f_bar"] - t / resumo["T_bar"],
            )
    for linha in tabela:
        im, versao, coef = linha["imagem"], linha["versao"], linha["termo"]
        ajuste = dados["imagens"][im]["variantes"][versao]["I_fixo"]
        assert float(linha["teoria_projetada"]) == ajuste["coeficientes_projetados"][coef]
        assert float(linha["empirico_segundos"]) == ajuste["coeficientes_empiricos"][coef]
        assert float(linha["teoria_normalizada"]) == pytest.approx(
            float(linha["teoria_projetada"]) / float(linha["f_bar"]),
        )
        assert float(linha["empirico_normalizado"]) == pytest.approx(
            float(linha["empirico_segundos"]) / float(linha["T_bar_segundos"]),
        )
    for im, imagem in dados["imagens"].items():
        for versao, vers in imagem["variantes"].items():
            for regime in ("I_fixo", "I_efetivo"):
                assert vers[regime]["media_f_hat"] == pytest.approx(1)
                assert vers[regime]["media_T_hat"] == pytest.approx(1)
                assert vers[regime]["T_bar"] == pytest.approx(vers[regime]["T_bar_ajustado"], abs=1e-12)
            pontos = [l for l in grade if l["imagem"] == im and l["versao"] == versao]
            assert vers["I_fixo"]["desvio_abs_medio"] == pytest.approx(
                sum(abs(float(l["residuo_normalizado_fixo"])) for l in pontos) / 15,
            )
            for nome in gerador.FIGURAS:
                caminho = RESULTADOS / "figuras" / im / versao / nome
                with Image.open(caminho) as figura:
                    assert figura.format == "PNG" and figura.width >= 1500
                    figura.verify()
    for linha in ganhos:
        im = dados["imagens"][linha["imagem"]]["imagem_historica"]
        n, k = historico.ponto(linha)
        T_base, T_missao = (historico.numero(series[im, v, n, k]["tempo_medio"]) for v in historico.VARIANTES)
        assert float(linha["delta_T_segundos"]) == T_missao - T_base
        assert float(linha["reducao_tempo"]) == pytest.approx(1 - T_missao / T_base)


@pytest.mark.filterwarnings("ignore:.*is an invalid escape sequence:SyntaxWarning")
def test_compatibilidade_com_leitores_do_gerador_original():
    nome = "gerador_graficos_credito3_alunos"
    spec = importlib.util.spec_from_file_location(nome, RAIZ / "originais" / f"{nome}.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    json_missao = RESULTADOS / "foca_audit_resultado.json"
    dados = historico.ler_json(RESULTADOS / "analise_empirica.json")
    referencia = dados["imagens"]["I1"]
    I = referencia["I_referencia"]
    coefs_originais, _, _ = modulo.carregar_coeficientes_foca(str(json_missao), I)
    assert coefs_originais == referencia["variantes"]["unrolling"]["I_fixo"]["coeficientes_avaliados"]
    csv_compat = RESULTADOS / "tempos_gerador_oficial_I1_unrolling.csv"
    matrizes = modulo.carregar_tempos_csv(csv_compat), gerador.carregar_tempos_csv(csv_compat)
    for oficial, adaptada in zip(*matrizes, strict=True):
        np.testing.assert_array_equal(oficial, adaptada)
    resultado_oficial = modulo.processar_analise_comparativa(coefs_originais, *matrizes[0], I)
    assert resultado_oficial["f_bar"] == pytest.approx(referencia["variantes"]["unrolling"]["I_fixo"]["f_bar"])
    assert resultado_oficial["T_bar"] == pytest.approx(referencia["variantes"]["unrolling"]["I_fixo"]["T_bar"])
