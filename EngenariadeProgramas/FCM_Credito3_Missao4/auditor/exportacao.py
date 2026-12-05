"""Confronto algébrico, classificação dos blocos e exportação do auditor."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import sympy as sp

from .contagem import Auditoria, ErroAuditoria, I, K, Linha, Vetor, n, somar


TERMOS = {
    "theta_nK2": ("Theta", n * K**2),
    "alpha0_nK": ("Alpha", n * K),
    "beta0_n": ("Beta", n),
    "gamma0_K": ("Gamma", K),
    "delta0_1": ("Delta", sp.Integer(1)),
}
BLOCOS = ("A0", "A1", "A2", "A3", "B0", "B1", "B2")


def cinco_coeficientes(f: sp.Expr) -> dict[str, dict[str, int]]:
    try:
        polinomio = sp.Poly(f, n, K)
    except sp.PolynomialError as erro:
        raise ErroAuditoria(f"expressão não polinomial em n e K: {f}") from erro
    coeficientes = {}
    reconstruido = sp.Integer(0)
    for nome, (_, monomio) in TERMOS.items():
        coef = sp.expand(polinomio.coeff_monomial(monomio))
        c_iter, c_fixo = coef.coeff(I, 1), coef.subs(I, 0)
        if coef != c_iter * I + c_fixo or not c_iter.is_Integer or not c_fixo.is_Integer:
            raise ErroAuditoria(f"coeficiente {nome} fora da forma inteira c_iter*I + c_fixo: {coef}")
        coeficientes[nome] = {"c_iter": int(c_iter), "c_fixo": int(c_fixo)}
        reconstruido += coef * monomio
    if sp.expand(f - reconstruido) != 0:
        raise ErroAuditoria(f"monômios fora da família de cinco termos: {sp.expand(f - reconstruido)}")
    return coeficientes


def decompor(vetor: Vetor) -> dict[str, Vetor]:
    for componente in vetor:
        cinco_coeficientes(componente)
    polinomios = [sp.Poly(componente, n, K) for componente in vetor]
    return {
        cor: Vetor(*(polinomio.coeff_monomial(monomio) for polinomio in polinomios))
        for cor, monomio in TERMOS.values()
    }


def escolher_bloco(linha: Linha, faixas: dict) -> str:
    for bloco, intervalos in faixas.items():
        if any(inicio <= linha.numero <= fim for inicio, fim in intervalos):
            if bloco[0] != linha.grupo:
                raise ErroAuditoria(f"linha {linha.numero} no bloco {bloco} e grupo {linha.grupo}")
            return bloco
    return f"{linha.grupo}0" if faixas else linha.grupo


def strings(vetor: Vetor) -> list[str]:
    return [str(valor) for valor in vetor]


def polinomios(vetor: Vetor) -> dict[str, str]:
    return {**dict(zip("OCA", strings(vetor))), "f": str(vetor.f)}


def detalhar(auditoria: Auditoria, mapa: dict) -> tuple[dict, list[tuple[Linha, str]]]:
    faixas = mapa.get(auditoria.sha256, {})
    linhas = [(linha, escolher_bloco(linha, faixas)) for linha in auditoria.linhas]
    nomes_blocos = BLOCOS if faixas else ("A", "B")
    blocos = {
        nome: somar(linha.efetivo for linha, bloco in linhas if nome == bloco)
        for nome in nomes_blocos
    }
    grupos = {
        grupo: somar(vetor for nome, vetor in blocos.items() if nome.startswith(grupo))
        for grupo in ("A", "B")
    }
    if grupos["A"] + grupos["B"] != auditoria.total or any(
        sp.sympify(valor).has(I) for valor in grupos["A"]
    ):
        raise ErroAuditoria(f"{auditoria.arquivo}: subtotais A/B inconsistentes")
    grupo_b_fixo = Vetor(*(sp.sympify(valor).subs(I, 0) for valor in grupos["B"]))
    b_por_iteracao = Vetor(*(sp.expand(valor / I) for valor in grupos["B"] - grupo_b_fixo))
    return {
        "arquivo": auditoria.arquivo,
        "sha256": auditoria.sha256,
        "funcao": auditoria.funcao,
        "polinomios": polinomios(auditoria.total),
        "coeficientes_f": cinco_coeficientes(auditoria.total.f),
        "blocos": {nome: strings(vetor) for nome, vetor in blocos.items()},
        "escopos_por_bloco": {
            nome: {cor: strings(parcela) for cor, parcela in decompor(vetor).items()}
            for nome, vetor in blocos.items()
        },
        "grupos": {nome: strings(vetor) for nome, vetor in grupos.items()},
        "grupo_B_fixo": strings(grupo_b_fixo),
        "grupo_B_por_iteracao": strings(b_por_iteracao),
    }, linhas


CAMPOS_LINHA = (
    "Linha", "Escopo de laços ativo", "Grupo", "Bloco", "Vetor local [O,C,A]",
    "Frequência", "Contribuição [O,C,A]", "Código Python", "Nota",
)


def dados_linha(linha: Linha, bloco: str) -> tuple:
    return (
        linha.numero, " > ".join(linha.escopo) or "—", linha.grupo, bloco,
        representar_vetor(linha.local), str(linha.frequencia),
        representar_vetor(linha.efetivo), linha.codigo.rstrip(), linha.nota,
    )


def representar_vetor(vetor) -> str:
    return f"[{', '.join(map(str, vetor))}]"


def tabela_terminal(linhas: list[tuple[Linha, str]]) -> list[str]:
    return [
        " | ".join(CAMPOS_LINHA),
        *(" | ".join(map(str, dados_linha(linha, bloco))) for linha, bloco in linhas),
    ]


def agrupar_f(coeficientes: dict) -> str:
    parcelas = []
    for nome, (_, monomio) in TERMOS.items():
        termo = coeficientes[nome]
        coef = termo["c_iter"] * I + termo["c_fixo"]
        if coef != 0:
            parcelas.append(f"({coef})*{monomio}" if monomio != 1 else f"({coef})")
    return " + ".join(parcelas) or "0"


def resumo_terminal(parte: dict) -> list[str]:
    linhas = []
    for bloco, vetor in parte["blocos"].items():
        escopos = (cor for cor, parcela in parte["escopos_por_bloco"][bloco].items()
                   if any(parcela_comp != "0" for parcela_comp in parcela))
        linhas.append(f"{bloco} = {representar_vetor(vetor)} ({', '.join(escopos)})")
    for grupo, vetor in parte["grupos"].items():
        linhas.append(f"Subtotal Grupo {grupo} = {representar_vetor(vetor)}")
    linhas.append(f"Grupo B fixo = {representar_vetor(parte['grupo_B_fixo'])}")
    linhas.append(f"Grupo B por iteração = {representar_vetor(parte['grupo_B_por_iteracao'])}")
    linhas.extend(f"{nome}(n,K,I) = {valor}" for nome, valor in parte["polinomios"].items())
    linhas.append(f"f coletado por escopo = {agrupar_f(parte['coeficientes_f'])}")
    return linhas


def confronto_oficial(base: Auditoria, referencia: dict, linhas: list[tuple[Linha, str]]):
    if base.sha256 != referencia.get("sha256_codigo"):
        return None
    oficial = sp.sympify(referencia["polinomio_f"], locals={"n": n, "K": K, "I": I})
    diferenca = sp.expand(base.total.f - oficial)
    retorno = somar(
        linha.efetivo for linha, _ in linhas if linha.nota == "avaliação da expressão de retorno"
    )
    return {
        "arquivo": referencia["arquivo"],
        "polinomio_f": str(sp.expand(oficial)),
        "coeficientes_f": cinco_coeficientes(oficial),
        "delta_base_derivada": str(diferenca),
        "vetor_expressao_retorno": strings(retorno),
        "diferenca_sob_exclusao_do_retorno": str(sp.expand(diferenca - retorno.f)),
    }


def exportar(base: Auditoria, missao: Auditoria, destino: Path, configuracao: dict) -> str:
    mapa = configuracao["por_sha256"]
    det_base, linhas_base = detalhar(base, mapa)
    det_missao, linhas_missao = detalhar(missao, mapa)
    delta = missao.total - base.total
    oficial = confronto_oficial(base, configuracao["referencia_baseline"], linhas_base)
    detalhes = {
        "base": det_base,
        "missao": det_missao,
        "delta": polinomios(delta),
        "delta_por_escopo": {cor: strings(vetor) for cor, vetor in decompor(delta).items()},
        "referencia_oficial": oficial,
    }
    professor = {
        "arquivo_base": base.arquivo,
        "arquivo_auditado": missao.arquivo,
        "polinomio_f_base": det_base["polinomios"]["f"],
        "polinomio_f_missao": det_missao["polinomios"]["f"],
        "delta_f": detalhes["delta"]["f"],
        "coeficientes_f": det_missao["coeficientes_f"],
    }

    log = ["Auditoria estática F.O.C.A. — função " + base.funcao,
           "Pipeline interno; imports, MAIN e bancada externos ao escopo.",
           "Excluir chamadas de I/O e metadados (print, len, list, Image.new, getdata etc.).",
           "A atribuição externa permanece; .putdata custa 1A pela regra expressa.",
           "Nas condições, comparar f dos ramos e conservar o vetor inteiro escolhido.",
           "Modelo por limite analítico: guardas com break preservam a trajetória sem parada.",
           "Frequências zero sinalizam caminhos descartados; no for, g1 e gr são linhas distintas."]
    csv_linhas = io.StringIO(newline="")
    escritor = csv.writer(csv_linhas)
    escritor.writerow(("Implementação", *CAMPOS_LINHA))
    for nome, parte, linhas in (("Baseline", det_base, linhas_base),
                               ("Missão", det_missao, linhas_missao)):
        log.extend(("", f"=== {nome} — {parte['arquivo']} ===", f"SHA-256: {parte['sha256']}"))
        log.extend(tabela_terminal(linhas))
        log.extend(("", *resumo_terminal(parte)))
        escritor.writerows((nome, *dados_linha(linha, bloco)) for linha, bloco in linhas)

    log.extend(("", "=== Diferença Missão − Baseline derivado ==="))
    log.extend(f"Delta_{nome} = {valor}" for nome, valor in detalhes["delta"].items())
    log.extend(
        f"{cor} ({monomio}): {representar_vetor(detalhes['delta_por_escopo'][cor])}"
        for cor, monomio in TERMOS.values()
        if any(item != "0" for item in detalhes["delta_por_escopo"][cor])
    )
    if oficial is not None:
        log.extend(("", "=== Confronto com a referência independente do template ===",
                    f"f_Base oficial = {oficial['polinomio_f']}",
                    f"Baseline derivado − oficial = {oficial['delta_base_derivada']}",
                    f"Expressão de retorno = {representar_vetor(oficial['vetor_expressao_retorno'])}",
                    "Se excluída a expressão de retorno, a diferença seria "
                    + oficial["diferenca_sob_exclusao_do_retorno"] + "."))

    texto = "\n".join(log) + "\n"
    destino.mkdir(parents=True, exist_ok=True)
    (destino / "auditoria_foca_log.txt").write_text(texto, encoding="utf-8")
    (destino / "auditoria_foca_linhas.csv").write_text(
        csv_linhas.getvalue(), encoding="utf-8", newline=""
    )
    for nome, dados in (("foca_audit_resultado", professor), ("foca_audit_detalhes", detalhes)):
        texto_json = json.dumps(dados, ensure_ascii=False, indent=2) + "\n"
        (destino / f"{nome}.json").write_text(texto_json, encoding="utf-8")
    return texto
