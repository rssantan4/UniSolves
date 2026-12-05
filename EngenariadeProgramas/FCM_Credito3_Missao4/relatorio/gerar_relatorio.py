"""Preenche as tabelas pelo resultado auditado e compila o ZIP em diretório isolado."""

import argparse
import csv
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import sympy as sp


RELATORIO = Path(__file__).resolve().parent
RESULTADOS = RELATORIO.parent / "resultados"
NOME = "Relatorio_Credito3_FOCA_AntiTeam"
FIGURAS = (
    "fig1_curvas_2D_por_K.png",
    "fig2_curvas_2D_por_n.png",
    "fig3_superficie_3D_foca.png",
)

n, K, I = sp.symbols("n K I", integer=True)
SIMBOLOS = {"n": n, "K": K, "I": I}
MONOMIOS = ((n * K**2, "nK^2"), (n * K, "nK"), (n, "n"), (K, "K"), (sp.Integer(1), ""))
COEF_CINCO = ("theta_nK2", "alpha0_nK", "beta0_n", "gamma0_K", "delta0_1")
COEF_QUATRO = ("alpha", "beta", "gamma", "delta")
FAIXAS_RGB = {
    "Numerador": ((82, 83), (82, 84), I * n * K),
    "Centroide": ((86, 90), (87, 98), I * K),
    "Distancia": ((109, 111), (117, 122), I * n * K),
}


def ler_json(nome):
    return json.loads((RESULTADOS / nome).read_text(encoding="utf-8"))


def expressao(valor):
    return sp.sympify(valor, locals=SIMBOLOS)


def polinomio_latex(valor):
    polinomio = sp.Poly(expressao(valor), n, K)
    parcelas = []
    for monomio, latex_monomio in MONOMIOS:
        coef = polinomio.coeff_monomial(monomio)
        if not coef:
            continue
        negativo = coef.could_extract_minus_sign()
        if negativo:
            coef = -coef
        if monomio == 1:
            parcela = sp.latex(coef)
        elif coef == 1:
            parcela = latex_monomio
        else:
            fator = sp.latex(coef)
            if coef.is_Add:
                fator = f"({fator})"
            parcela = fator + r"\," + latex_monomio
        parcelas.append(("-" if negativo else "+", parcela))
    if not parcelas:
        return "0"
    sinal, primeira = parcelas[0]
    cauda = "".join(f" {s} {p}" for s, p in parcelas[1:])
    return ("-" if sinal == "-" else "") + primeira + cauda


def celula_vetor(valor):
    expr = expressao(valor)
    if expr.has(I) and expr.subs(I, 0) == 0:
        parte = polinomio_latex(sp.expand(expr / I))
        return f"I({parte})"
    return polinomio_latex(expr)


def linha_matematica(celulas):
    return " & ".join(f"${celula}$" for celula in celulas)


def familia(coeficientes):
    return [
        coeficientes[chave]["c_iter"] * I + coeficientes[chave]["c_fixo"]
        for chave in COEF_CINCO
    ]


def decimal(valor, casas):
    return f"{valor:,.{casas}f}".replace(",", r"\,").replace(".", "{,}")


def cientifico(valor):
    mantissa, expoente = f"{valor:.5e}".split("e")
    return mantissa.replace(".", "{,}") + rf"\times 10^{{{int(expoente)}}}"


def macros_blocos_rgb():
    """Recupera os vetores AST por ocorrência das três faixas da seção 2.1."""
    with (RESULTADOS / "auditoria_foca_linhas.csv").open(encoding="utf-8", newline="") as arquivo:
        linhas = list(csv.DictReader(arquivo))

    dados = {}
    for bloco, (base, missao, escopo) in FAIXAS_RGB.items():
        for variante, (inicio, fim) in (("Baseline", base), ("Missão", missao)):
            selecao = [
                linha for linha in linhas
                if linha["Implementação"] == variante and inicio <= int(linha["Linha"]) <= fim
            ]
            if not selecao:
                raise ValueError(f"faixa RGB ausente da auditoria: {variante}, {inicio}–{fim}")
            contribuicoes = [expressao(linha["Contribuição [O,C,A]"]) for linha in selecao]
            vetor = [sp.cancel(sum(coluna) / escopo) for coluna in zip(*contribuicoes, strict=True)]
            if len(vetor) != 3 or any(v.is_Integer is not True for v in vetor):
                raise ValueError(f"vetor local inválido na auditoria RGB: {variante}, {bloco}")
            sufixo = "Base" if variante == "Baseline" else "Missao"
            dados["ast" + bloco + sufixo] = f"[{','.join(sp.latex(v) for v in vetor)}]"
            dados["linhas" + bloco + sufixo] = f"{inicio}--{fim}"
    return dados


def macros_relatorio(audit, empirico):
    imagens = empirico["imagens"]
    imagem = imagens["I1"]
    i_ref = imagem["I_referencia"]
    base, missao, oficial = (audit[k] for k in ("base", "missao", "referencia_oficial"))
    variantes = imagem["variantes"]
    puro_hist = variantes["baseline"]["I_fixo"]
    missao_hist = variantes["unrolling"]["I_fixo"]

    dados = {
        "Iref": i_ref,
        "IrefI2": imagens["I2"]["I_referencia"],
        "IrefI3": imagens["I3"]["I_referencia"],
        "gapOficial": sp.latex(expressao(oficial["delta_base_derivada"])),
        "oficialf": polinomio_latex(oficial["polinomio_f"]),
    }
    for nome in ("base", "missao", "delta"):
        polinomios = audit[nome] if nome == "delta" else audit[nome]["polinomios"]
        for componente, valor in polinomios.items():
            dados[nome + componente] = polinomio_latex(valor)

    for codigo, vetor in missao["blocos"].items():
        dados["bloco" + codigo] = linha_matematica(celula_vetor(v) for v in vetor)
    for nome, vetor in (
        ("grupoA", missao["grupos"]["A"]),
        ("grupoBIteracao", missao["grupo_B_por_iteracao"]),
        ("grupoBFixo", missao["grupo_B_fixo"]),
    ):
        dados[nome] = linha_matematica(celula_vetor(v) for v in vetor)

    ref, base_coefs, missao_coefs = (
        familia(item["coeficientes_f"]) for item in (oficial, base, missao)
    )
    delta_coefs = [m - b for b, m in zip(base_coefs, missao_coefs, strict=True)]
    for rotulo, coefs in (
        ("Oficial", ref), ("Base", base_coefs), ("Missao", missao_coefs),
        ("Delta", delta_coefs),
    ):
        dados["coef" + rotulo] = linha_matematica(sp.latex(coef) for coef in coefs)
        dados["coef" + rotulo + "Ref"] = linha_matematica(
            sp.latex(coef.subs(I, i_ref)) for coef in coefs
        )

    for rotulo, variante, analise, esperado in (
        ("Puro", "baseline", puro_hist, base_coefs),
        ("Missao", "unrolling", missao_hist, missao_coefs),
    ):
        valores = analise["coeficientes_avaliados"]
        if any(valores[chave] != coef.subs(I, i_ref)
               for chave, coef in zip(COEF_CINCO, esperado, strict=True)):
            raise ValueError(f"coeficientes inconsistentes entre auditoria e análise em {rotulo}")
        for sufixo, chave, formatar in (
            ("Proj", "coeficientes_projetados", lambda v: decimal(v, 0)),
            ("Exp", "coeficientes_empiricos", cientifico),
            ("ProjNorm", "coeficientes_projetados_normalizados", cientifico),
            ("ExpNorm", "coeficientes_empiricos_normalizados", cientifico),
        ):
            dados["coef" + rotulo + sufixo] = linha_matematica(
                formatar(analise[chave][c]) for c in COEF_QUATRO
            )
        efetivo = variantes[variante]["I_efetivo"]
        for prefixo, valor, casas in (
            ("fBar", analise["f_bar"], 1),
            ("TBar", analise["T_bar"], 9),
            ("TBarAjust", analise["T_bar_ajustado"], 9),
            ("mae", analise["desvio_abs_medio"], 4),
            ("maeEfetivo", efetivo["desvio_abs_medio"], 4),
            ("rmse", analise["rmse_normalizado"], 4),
            ("r", analise["r_pearson"], 4),
            ("max", analise["desvio_abs_max"], 4),
        ):
            if not math.isfinite(valor):
                raise ValueError(f"valor não finito em {prefixo}{rotulo}")
            dados[prefixo + rotulo] = decimal(valor, casas)

    dados["betaOrigem"] = str(missao_hist["coeficientes_avaliados"]["beta0_n"])
    dados["betaProj"] = decimal(missao_hist["coeficientes_projetados"]["beta"], 0)
    for rotulo, chave in (("F", "I_fixo"), ("T", "tempo")):
        reducao = imagem["reducao"][chave]
        for sufixo, estatistica in (
            ("min", "min"), ("max", "max"), ("med", "media"),
            ("medias", "razao_das_medias"),
        ):
            dados["ganho" + rotulo + sufixo] = decimal(100 * reducao[estatistica], 2)
    return dados


def compilar(pasta, motor):
    if motor == "tectonic":
        argumentos = ["tectonic", "--untrusted", "--keep-logs", "main.tex"]
        repeticoes = 1
    else:
        argumentos = ["xelatex", "-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode", "main.tex"]
        repeticoes = 2
    for _ in range(repeticoes):
        processo = subprocess.run(
            argumentos, cwd=pasta, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, check=False,
        )
        if processo.returncode:
            raise RuntimeError("Compilação isolada falhou:\n" + processo.stdout)
    log = (pasta / "main.log").read_text(encoding="utf-8", errors="replace")
    avisos = re.findall(
        r"^.*(?:Overfull \\[hv]box|Missing character:|undefined references).*",
        log,
        flags=re.MULTILINE,
    )
    if avisos:
        raise RuntimeError("Avisos de integridade no PDF:\n" + "\n".join(avisos))


def montar_pacote(dados, motor):
    with TemporaryDirectory(prefix="credito3-relatorio-") as tmp:
        raiz = Path(tmp)
        fontes = raiz / "fontes_relatorio"
        fontes.mkdir()
        (fontes / "figuras").mkdir()
        for nome in ("main.tex", "LEIA_NO_OVERLEAF.txt"):
            shutil.copyfile(RELATORIO / nome, fontes / nome)
        shutil.copytree(RELATORIO / "fontes", fontes / "fontes")
        for figura in FIGURAS:
            shutil.copyfile(
                RESULTADOS / "figuras" / "I1" / "unrolling" / figura,
                fontes / "figuras" / figura,
            )
        comando_dados = [
            "% Gerado a partir da auditoria AST e da campanha homologada. Não editar.",
            *(rf"\expandafter\def\csname foca:{nome}\endcsname{{{valor}}}"
              for nome, valor in dados.items()),
        ]
        (fontes / "dados_foca.tex").write_text("\n".join(comando_dados) + "\n", encoding="utf-8")

        pacote = raiz / f"{NOME}_Overleaf.zip"
        with ZipFile(pacote, "w", ZIP_DEFLATED) as arquivo:
            for caminho in sorted(fontes.rglob("*")):
                if caminho.is_file():
                    arquivo.write(caminho, caminho.relative_to(fontes))
        destino = raiz / "compilacao_isolada"
        with ZipFile(pacote) as arquivo:
            arquivo.extractall(destino)
        compilar(destino, motor)

        shutil.copyfile(fontes / "dados_foca.tex", RELATORIO / "dados_foca.tex")
        shutil.copytree(fontes / "figuras", RELATORIO / "figuras", dirs_exist_ok=True)
        shutil.copyfile(destino / "main.pdf", RELATORIO / f"{NOME}.pdf")
        shutil.copyfile(pacote, RELATORIO / pacote.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--motor", choices=("xelatex", "tectonic"))
    args = parser.parse_args()
    motor = args.motor or next((m for m in ("xelatex", "tectonic") if shutil.which(m)), None)
    if not motor or not shutil.which(motor):
        parser.error("instale XeLaTeX ou Tectonic para compilar o pacote")
    macros = macros_relatorio(ler_json("foca_audit_detalhes.json"), ler_json("analise_empirica.json"))
    macros.update(macros_blocos_rgb())
    montar_pacote(macros, motor)
    print(f"PDF compilado com {motor} a partir do ZIP extraído em diretório isolado.")
    print(f"relatorio/{NOME}.pdf")
    print(f"relatorio/{NOME}_Overleaf.zip")


if __name__ == "__main__":
    main()
