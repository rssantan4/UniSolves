import csv
import json
from pathlib import Path
import subprocess
import sys
import textwrap

import pytest
import sympy as sp

from auditor.contagem import ErroAuditoria, I, K, Vetor, auditar_arquivo, auditar_fonte, n, somar
from auditor.exportacao import cinco_coeficientes


RAIZ = Path(__file__).resolve().parents[1]


def auditar(corpo: str):
    fonte = "def fcm_processar_imagem():\n" + textwrap.indent(textwrap.dedent(corpo).strip(), "    ")
    return auditar_fonte(fonte, "exemplo.py")


@pytest.mark.parametrize(("limite", "esperado"), [
    ("0", Vetor(1, 1, 6)),
    ("3", Vetor(4, 4, 18)),
    ("1, 9, 2", Vetor(5, 5, 22)),
    ("9, 0, -3", Vetor(4, 4, 18)),
    ("9, 0, 1", Vetor(1, 1, 6)),
])
def test_gestao_com_teste_extra_mesmo_sem_iteracao(limite, esperado):
    assert auditar(f"for c in range({limite}):\n    pass").total == esperado


def test_limite_e_custo_de_avaliacao_do_range():
    assert auditar("for i in range(N + 1):\n    pass").total == Vetor(n + 3, n + 2, 4*n + 10)


def test_simbolo_iterativo_com_limite_explicito():
    resultado = auditar("for i in range(0, max_iter):\n    pass")
    assert {linha.grupo for linha in resultado.linhas} == {"B"}
    assert resultado.total == Vetor(I + 1, I + 1, 4*I + 6)


def test_lacos_simbolicos_aninhados_e_pilha_de_escopos():
    resultado = auditar("""
        for volta in range(max_iter):
            for pixel in range(N):
                for k in range(num_clusters):
                    valor += x
    """)
    assert resultado.total == Vetor(
        2*I*K*n + 2*I*n + 2*I + 1,
        I*K*n + 2*I*n + 2*I + 1,
        5*I*K*n + 10*I*n + 10*I + 6,
    )
    corpo = resultado.linhas[-1]
    assert corpo.escopo == ("volta:I", "pixel:n", "k:K")
    assert corpo.frequencia == I*n*K
    assert corpo.local == Vetor(1, 0, 1)
    assert somar(linha.efetivo for linha in resultado.linhas) == resultado.total


def test_aliases_constantes_e_desempacotamento_simultaneo():
    resultado = auditar("""
        a, b = 2, 4
        a, b = b, a
        limite = b
        iteracoes = max_iter
        for t in range(iteracoes):
            for i in range(limite):
                pass
    """)
    # A inicialização tem seis atribuições e as duas alocações da tupla (b, a).
    # O laço mais interno tem L=2.
    assert resultado.total == Vetor(4*I + 1, 4*I + 1, 18*I + 14)


def test_posicao_do_indice_nao_substitui_chave_k():
    with pytest.raises(ErroAuditoria, match=r"limite não resolvido: range\(k\)"):
        auditar("""
            for k in range(K):
                for j in range(k):
                    pass
        """)


def test_limite_variante_entre_iteracoes_emite_diagnostico():
    with pytest.raises(ErroAuditoria, match="limite não resolvido"):
        auditar("""
            limite = 3
            for i in range(N):
                for j in range(limite):
                    pass
                limite += 1
        """)


def test_lista_local_com_cardinalidade_estatica():
    assert auditar("x = [1, 2]\nfor i in x:\n    pass").total == Vetor(3, 3, 15)


def test_mutacao_de_lista_local_invalida_cardinalidade_inferida():
    with pytest.raises(ErroAuditoria, match="iterável sem cardinalidade conhecida"):
        auditar("""
            x = []
            y = x
            y.append(1)
            for i in x:
                pass
        """)


def test_atribuicoes_indices_operacoes_replicacao_e_booleanos():
    resultado = auditar("""
        largura, altura = img.size
        x[i + 1] += -v * 4
        vetor = [-1.0] * (N + 2)
        a = b = x[0]
        t = 1 < x < 3 and not y or z
    """)
    assert [linha.local for linha in resultado.linhas] == [
        Vetor(0, 0, 2), Vetor(4, 0, 1), Vetor(2, 0, 1), Vetor(0, 0, 2), Vetor(0, 5, 1),
    ]


def test_condicional_conserva_vetor_de_um_unico_ramo():
    resultado = auditar("""
        if x > y:
            a = (x + y) + (x - y)
        else:
            a = x
            b = y
            c = x
    """)
    assert resultado.total == Vetor(3, 1, 1)
    assert [linha.frequencia for linha in resultado.linhas] == [1, 1, 0, 0, 0]


def test_condicional_de_limites_sem_ordenacao_emite_diagnostico():
    with pytest.raises(ErroAuditoria, match="ramos sem ordem de custo demonstrável"):
        auditar("""
            if predicado:
                for i in range(N):
                    pass
            else:
                for j in range(K):
                    pass
        """)


def test_ternaria_soma_condicao_e_ramo_mais_caro():
    assert auditar("t = x + y if x > 1 else abs(y)").total == Vetor(1, 2, 1)


def test_condicao_literal_nao_conta_caminho_impossivel():
    resultado = auditar("""
        t = x if 1 <= 2 else abs(y)
        if False:
            t = x + y
    """)
    assert resultado.total == Vetor(0, 1, 1)


def test_guarda_com_break_exclui_prefixo_e_poda():
    resultado = auditar("""
        for k in range(K):
            if d == 0:
                row[k] = 1
                for j in range(K):
                    row[j] = 0
                break
            t = x + y
    """)
    assert resultado.total == Vetor(2*K + 1, 2*K + 1, 5*K + 6)
    assert all(linha.frequencia == 0 for linha in resultado.linhas if linha.nota.startswith("ramo excluído"))
    condicao = next(linha for linha in resultado.linhas if "guarda sem disparo" in linha.nota)
    assert condicao.local == Vetor(0, 1, 0)
    assert condicao.frequencia == K


def test_break_incondicional_diagnostica_ausencia_de_regime_completo():
    with pytest.raises(ErroAuditoria, match="sem caminho completo"):
        auditar("for c in range(K):\n    if 0 == 0:\n        break")


def test_nativas_tuplas_listas_dinamicas_e_exclusoes():
    resultado = auditar("""
        arr = [float(p[0]), int(p[1]), abs(p[2])]
        arr.append((p[0], p[1]))
        val = random.random()
        paleta = [[-1, 2], [3, 4]]
        y = Image.new("RGB", (a, b))
        pixels = list(img.getdata())
        y.putdata(pixels)
        print(f"{val}")
        return arr, y
    """)
    assert [linha.local for linha in resultado.linhas] == [
        Vetor(3, 1, 5), Vetor(0, 0, 3), Vetor(1, 0, 2),
        Vetor(0, 0, 1), Vetor(0, 0, 1), Vetor(0, 0, 1),
        Vetor(0, 0, 1), Vetor(), Vetor(0, 0, 2),
    ]
    assert resultado.total == Vetor(4, 1, 16)


@pytest.mark.parametrize(("corpo", "mensagem"), [
    ("valor = custo_desconhecido(1)", "chamada sem regra"),
    ("x = [i for i in range(3)]", "expressão AST sem regra: ListComp"),
    ("x = y in z", "expressão AST sem regra: Compare"),
    ("while True:\n    pass", "instrução AST sem regra: While"),
    ("for i in range(4):\n    pass\nelse:\n    pass", "for/else sem regra"),
    ("if x:\n    return x", "retorno antecipado sem regra"),
])
def test_diagnostico_com_arquivo_e_linha(corpo, mensagem):
    with pytest.raises(ErroAuditoria, match=f"exemplo.py:[0-9]+: {mensagem}"):
        auditar(corpo)


@pytest.mark.parametrize(("faixa_base", "faixa_missao", "frequencia", "base_manual", "missao_manual"), [
    ((82, 83), (82, 84), I*n*K, Vetor(10, 4, 21), Vetor(6, 0, 3)),
    ((86, 90), (87, 98), I*K, Vetor(7, 7, 21), Vetor(3, 3, 3)),
    ((109, 111), (117, 122), I*n*K, Vetor(13, 4, 24), Vetor(9, 0, 6)),
])
def test_homologacao_manual_dos_blocos_rgb_reais(faixa_base, faixa_missao, frequencia,
                                                 base_manual, missao_manual):
    def subtotal(nome, faixa):
        auditoria = auditar_arquivo(RAIZ / "src" / nome)
        return somar(linha.efetivo for linha in auditoria.linhas if faixa[0] <= linha.numero <= faixa[1])

    base = subtotal("FCM_PURO_v3.py", faixa_base)
    missao = subtotal("fcm_missao.py", faixa_missao)
    assert base == base_manual * frequencia
    assert missao == missao_manual * frequencia
    assert missao - base == Vetor(-4, -4, -18) * frequencia


def test_extracao_de_cinco_coeficientes():
    f = 3*I*n*K**2 + (2*I + 5)*n*K + 7*n + I*K + 11
    esperado = {
        "theta_nK2": {"c_iter": 3, "c_fixo": 0},
        "alpha0_nK": {"c_iter": 2, "c_fixo": 5},
        "beta0_n": {"c_iter": 0, "c_fixo": 7},
        "gamma0_K": {"c_iter": 1, "c_fixo": 0},
        "delta0_1": {"c_iter": 0, "c_fixo": 11},
    }
    assert cinco_coeficientes(f) == esperado
    with pytest.raises(ErroAuditoria, match="monômios fora"):
        cinco_coeficientes(f + K**2)
    with pytest.raises(ErroAuditoria, match="fora da forma inteira"):
        cinco_coeficientes(f + I**2*n)


def test_cli_exclusao_de_main_formatos_e_identidade_dos_subtotais(tmp_path):
    for nome, passo in (("base.py", "x += 1"), ("missao.py", "x = 1")):
        (tmp_path / nome).write_text(
            "raise RuntimeError('a fonte deve apenas ser analisada')\n"
            "def fcm_processar_imagem():\n"
            "    x = 0\n"
            "    for i in range(0, max_iter):\n"
            f"        {passo}\n"
            "if __name__ == '__main__':\n"
            "    funcao_sem_regra()\n",
            encoding="utf-8",
        )
    proc = subprocess.run(
        [sys.executable, str(RAIZ / "auditor_foca.py"),
         "--base", "base.py", "--missao", "missao.py"],
        cwd=tmp_path, check=True, capture_output=True, text=False,
    )
    assert proc.stdout == (tmp_path / "auditoria_foca_log.txt").read_bytes()
    assert b"funcao_sem_regra" not in proc.stdout
    with (tmp_path / "auditoria_foca_linhas.csv").open(encoding="utf-8", newline="") as arquivo:
        assert len(list(csv.DictReader(arquivo))) == 8
    oficial = json.loads((tmp_path / "foca_audit_resultado.json").read_text(encoding="utf-8"))
    assert set(oficial) == {
        "arquivo_base", "arquivo_auditado", "polinomio_f_base", "polinomio_f_missao", "delta_f",
        "coeficientes_f",
    }
    assert oficial["arquivo_base"] == "base.py"
    assert oficial["delta_f"] == "-I"
    assert oficial["coeficientes_f"]["delta0_1"] == {"c_iter": 7, "c_fixo": 9}
    detalhes = json.loads((tmp_path / "foca_audit_detalhes.json").read_text(encoding="utf-8"))
    for caso in ("base", "missao"):
        parte = detalhes[caso]
        subtotal = somar(Vetor(*(sp.sympify(valor, locals={"I": I}) for valor in grupo))
                         for grupo in parte["grupos"].values())
        assert subtotal.f == sp.sympify(parte["polinomios"]["f"], locals={"I": I})
