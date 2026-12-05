"""Adaptação do gerador oficial à malha e às evidências da Anti-team."""

import argparse
import csv
import json
from fractions import Fraction
from pathlib import Path
from statistics import median

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter

if __package__:
    from . import historico
else:
    import historico

RAIZ = Path(__file__).resolve().parents[1]
COEF_F = ("theta_nK2", "alpha0_nK", "beta0_n", "gamma0_K", "delta0_1")
COEF_T = historico.COEF_T
VERSOES = {"baseline": "FCM Puro", "unrolling": "Loop Unrolling"}
CORES_K = ("#0072B2", "#D55E00", "#009E73")
CORES_N = ("#0072B2", "#D55E00", "#009E73", "#A8408A", "#514626")
N_GRADE, K_GRADE = np.meshgrid(historico.GRADE_N, historico.GRADE_K, indexing="ij")
FIGURAS = ("fig1_curvas_2D_por_K.png", "fig2_curvas_2D_por_n.png", "fig3_superficie_3D_foca.png")


def validar_coeficientes(simbolicos):
    if simbolicos.keys() != set(COEF_F):
        raise ValueError("O gerador requer cinco coeficientes simbólicos F.O.C.A.")
    for chave in COEF_F:
        coef = simbolicos[chave]
        if coef.keys() != {"c_iter", "c_fixo"} or any(type(x) is not int for x in coef.values()):
            raise ValueError(f"Coeficiente simbólico inválido: {chave}")
    if not any(x for coef in simbolicos.values() for x in coef.values()):
        raise ValueError("Coeficientes F.O.C.A. todos zerados")
    return simbolicos


def ler_coeficientes(json_missao, json_detalhes):
    missao = validar_coeficientes(historico.ler_json(json_missao)["coeficientes_f"])
    detalhes = historico.ler_json(json_detalhes)
    if missao != detalhes["missao"]["coeficientes_f"]:
        raise ValueError("O resultado oficial e o detalhamento divergem nos coeficientes da missão")
    base = validar_coeficientes(detalhes["base"]["coeficientes_f"])
    return {"baseline": base, "unrolling": missao}


def avaliar(simbolicos, iteracoes):
    return {
        chave: simbolicos[chave]["c_iter"] * iteracoes + simbolicos[chave]["c_fixo"]
        for chave in COEF_F
    }


def carregar_tempos_csv(caminho):
    """Lê uma única malha de tempos, no formato histórico ou no formato do professor."""
    linhas = historico.indexar(
        historico.ler_csv(caminho), historico.ponto, historico.PONTOS, caminho.name,
    )
    tempos = matriz([historico.numero(linhas[p]["tempo_medio"]) for p in historico.PONTOS])
    if (tempos <= 0).any():
        raise ValueError("A matriz de tempos deve ser estritamente positiva")
    return np.asarray(historico.GRADE_N), np.asarray(historico.GRADE_K), tempos


def matriz(valores):
    return np.array(valores).reshape(N_GRADE.shape)


def custo_analitico(coefs):
    theta, alpha0, beta0, gamma, delta = (coefs[c] for c in COEF_F)
    return theta * N_GRADE * K_GRADE**2 + alpha0 * N_GRADE * K_GRADE + beta0 * N_GRADE + gamma * K_GRADE + delta


def reta_quadratica(valores_k):
    """Resolve as duas equações normais de mínimos quadrados por racionais."""
    ks = tuple(Fraction(int(k)) for k in valores_k)
    if len(set(ks)) < 2:
        raise ValueError("A projeção exige pelo menos dois valores distintos de K")
    media_k = sum(ks) / len(ks)
    media_k2 = sum(k**2 for k in ks) / len(ks)
    c1 = sum((k - media_k) * (k**2 - media_k2) for k in ks) / sum((k - media_k)**2 for k in ks)
    return c1, media_k2 - c1 * media_k


def projetar(coefs, c1, c0):
    theta, alpha0, beta0, gamma, delta = (coefs[c] for c in COEF_F)
    return dict(zip(COEF_T, (alpha0 + c1 * theta, beta0 + c0 * theta, gamma, delta)))


def normalizar(superficie):
    if superficie.shape != N_GRADE.shape or not np.isfinite(superficie).all() or (superficie <= 0).any():
        raise ValueError("Superfície incompleta, não finita ou com valor não positivo")
    media = float(np.mean(superficie))
    normalizada = superficie / media
    if not np.isclose(normalizada.mean(), 1.0, rtol=0, atol=1e-12):
        raise ValueError("A normalização pela média não resultou em média unitária")
    return media, normalizada


def comparar_superficies(f, T, T_ajustado):
    f_bar, f_hat = normalizar(f)
    T_bar, T_hat = normalizar(T)
    T_bar_ajustado = float(T_ajustado.mean())
    if not np.isclose(T_bar, T_bar_ajustado, rtol=0, atol=1e-12):
        raise ValueError("As médias dos tempos medidos e ajustados não coincidem em tolerância de MQO")
    residuo = f_hat - T_hat
    i_max, j_max = np.unravel_index(np.argmax(np.abs(residuo)), residuo.shape)
    return {
        "f_bar": f_bar,
        "T_bar": T_bar,
        "T_bar_ajustado": T_bar_ajustado,
        "media_f_hat": float(f_hat.mean()),
        "media_T_hat": float(T_hat.mean()),
        "media_residuo": float(residuo.mean()),
        "desvio_abs_medio": float(np.abs(residuo).mean()),
        "rmse_normalizado": float(np.sqrt(np.mean(residuo**2))),
        "desvio_abs_max": float(np.abs(residuo).max()),
        "ponto_desvio_abs_max": {
            "n": int(N_GRADE[i_max, j_max]), "K": int(K_GRADE[i_max, j_max]),
            "residuo": float(residuo[i_max, j_max]),
        },
        "r_pearson": float(np.corrcoef(f_hat.ravel(), T_hat.ravel())[0, 1]),
    }, f_hat, T_hat


def resumir_reducao(base, missao):
    reducao = 1 - missao / base
    return {
        "min": float(reducao.min()),
        "max": float(reducao.max()),
        "media": float(reducao.mean()),
        "razao_das_medias": float(1 - missao.mean() / base.mean()),
    }


def configurar_eixos(ax, variavel, serie_fixa, cores, limite):
    guia = [
        Line2D([], [], color=cor, lw=2, label=f"${serie_fixa}={valor}$")
        for valor, cor in cores
    ]
    guia.extend((
        Line2D([], [], color="#252525", lw=2, marker="o", label="F.O.C.A. v3"),
        Line2D([], [], color="#252525", lw=1.7, linestyle="--", marker="s", label="Medido no Crédito 2"),
    ))
    ax.axhline(1, color="#666666", ls=":", lw=1, zorder=0)
    ax.grid(axis="y", color="#d8d8d8", linewidth=0.7, zorder=0)
    ax.set(
        xlabel="Pixels (n)" if variavel == "n" else "Número de clusters (K)",
        ylabel=r"Valor normalizado ($\hat{f}=f/\bar{f}$, $\hat{T}=T/\bar{T}$)",
        ylim=(0, limite),
    )
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(handles=guia, loc="upper left", frameon=False, fontsize=9, ncol=2)


def plotar_tres_graficos(destino, imagem, versao, iteracoes, f_hat, T_hat, limite, faixa_residuos):
    destino.mkdir(parents=True, exist_ok=True)
    n_vals, K_vals = historico.GRADE_N, historico.GRADE_K
    titulo = f"{imagem} · {VERSOES[versao]} · I fixo = {iteracoes}"

    # Mantém os dois cortes 2D e o painel superfície + resíduos do gerador oficial.
    for nome, x, fixos, cores, f, T, variavel, serie_fixa in (
        (FIGURAS[0], n_vals, K_vals, CORES_K, f_hat.T, T_hat.T, "n", "K"),
        (FIGURAS[1], K_vals, n_vals, CORES_N, f_hat, T_hat, "K", "n"),
    ):
        fig, ax = plt.subplots(figsize=(8, 4.25), layout="constrained")
        for cf, ct, cor in zip(f, T, cores, strict=True):
            ax.plot(x, cf, "-", marker="o", color=cor, linewidth=1.9, markersize=4)
            ax.plot(x, ct, "--", marker="s", color=cor, linewidth=1.6, markersize=4)
        ax.set_title(titulo, loc="left", weight="bold")
        ax.set_xticks(x)
        configurar_eixos(ax, variavel, serie_fixa, zip(fixos, cores, strict=True), limite)
        fig.savefig(destino / nome, dpi=200)
        plt.close(fig)

    fig = plt.figure(figsize=(11.5, 4.8), layout="constrained")
    fig.suptitle(titulo, weight="bold")
    ax1 = fig.add_subplot(1, 2, 1, projection="3d", proj_type="ortho")
    ax1.plot_surface(N_GRADE / 1000, K_GRADE, f_hat, color="#0072B2", alpha=0.50, edgecolor="#214C6C")
    ax1.plot_wireframe(N_GRADE / 1000, K_GRADE, T_hat, color="#B73621", linestyle="--", linewidth=1.1)
    ax1.scatter(N_GRADE / 1000, K_GRADE, T_hat, color="#B73621", depthshade=False, s=17)
    ax1.set_title("Superfícies sobre a grade")
    ax1.set_xlabel(r"$n$ ($\times 10^3$ pixels)")
    ax1.set_ylabel("$K$")
    ax1.set_zlabel("Valor normalizado")
    ax1.set_zticks(np.arange(0, limite, 1.0))
    ax1.set_zlim(0, limite)
    ax1.set_xticks((0, 1, 2, 3, 4))
    ax1.set_yticks(K_vals)
    ax1.view_init(elev=28, azim=-135)
    ax1.legend(handles=[
        Line2D([], [], color="#0072B2", lw=2, label=r"$\hat{f}$ analítico"),
        Line2D([], [], color="#B73621", ls="--", marker="o", label=r"$\hat{T}$ medido"),
    ], loc="upper left", frameon=False, fontsize=9)

    ax2 = fig.add_subplot(1, 2, 2)
    residuo = f_hat - T_hat
    mapa = ax2.imshow(
        residuo, cmap="RdBu_r", aspect="auto", origin="lower",
        norm=TwoSlopeNorm(0, -faixa_residuos, faixa_residuos),
    )
    ax2.set(
        title=r"Resíduo normalizado ($\hat{f} - \hat{T}$)",
        xlabel="$K$", ylabel="Pixels ($n$)",
        xticks=range(len(K_vals)), xticklabels=K_vals,
        yticks=range(len(n_vals)), yticklabels=n_vals,
    )
    for (i, j), valor in np.ndenumerate(residuo):
        cor = "white" if abs(valor) > 0.63 * faixa_residuos else "#19232b"
        ax2.text(j, i, f"{valor:+.3f}".replace(".", ","), color=cor, ha="center", va="center", weight="bold")
    fig.colorbar(
        mapa, ax=ax2, label="Diferença adimensional",
        format=FuncFormatter(lambda x, pos: f"{x:.1f}".replace(".", ",").replace("-", "−")),
    )
    fig.savefig(destino / FIGURAS[2], dpi=200)
    plt.close(fig)


def escrever_csv(caminho, linhas):
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=list(linhas[0]), lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(linhas)


def analisar(series, convergencia, ajustes, metadados, simbolicos):
    c1, c0 = reta_quadratica(historico.GRADE_K)
    projecao = {
        "c1": float(c1), "c0": float(c0),
        "c1_exato": str(c1), "c0_exato": str(c0),
        "residuos_K2": {str(k): str(k**2 - c1 * k - c0) for k in historico.GRADE_K},
    }
    dados = {
        "historico": metadados,
        "grade": {
            "n": list(historico.GRADE_N), "K": list(historico.GRADE_K),
            "n_bar": float(N_GRADE.mean()), "K_bar": float(K_GRADE.mean()),
            "K2_bar": float((K_GRADE**2).mean()),
            "K2_bar_exato": str(Fraction(sum(k**2 for k in historico.GRADE_K), len(historico.GRADE_K))),
        },
        "projecao": projecao,
        "imagens": {},
    }
    tabelas, grade, ganhos, graficos = [], [], [], {}
    for numero_imagem, im in enumerate(historico.IMAGENS, start=1):
        id_im = f"I{numero_imagem}"
        I_efetivo = matriz([int(convergencia[im, "baseline", *p]["I"]) for p in historico.PONTOS])
        I_fixo = int(median(I_efetivo.flat))
        variantes, superf = {}, {}
        for versao in historico.VARIANTES:
            linhas = [series[im, versao, *p] for p in historico.PONTOS]
            T = matriz([historico.numero(linha["tempo_medio"]) for linha in linhas])
            T_ajustado = matriz([historico.numero(linha["tempo_predito"]) for linha in linhas])
            ajuste = ajustes[im, versao]
            emp = ajuste["coeficientes"]
            coefs = avaliar(simbolicos[versao], I_fixo)
            coefs_proj = projetar(coefs, c1, c0)
            f_fixo = custo_analitico(coefs)
            f_efetivo = custo_analitico(avaliar(simbolicos[versao], I_efetivo))
            fixo, f_hat, T_hat = comparar_superficies(f_fixo, T, T_ajustado)
            efetivo, f_efetivo_hat, _ = comparar_superficies(f_efetivo, T, T_ajustado)
            teoria_norm = {chave: float(valor / fixo["f_bar"]) for chave, valor in coefs_proj.items()}
            emp_norm = {chave: valor / fixo["T_bar"] for chave, valor in emp.items()}
            f_proj = coefs_proj["alpha"] * N_GRADE * K_GRADE + coefs_proj["beta"] * N_GRADE + (
                coefs_proj["gamma"] * K_GRADE + coefs_proj["delta"]
            )
            if not np.isclose(float(f_proj.mean()), fixo["f_bar"], rtol=0, atol=1e-8):
                raise ValueError("A projeção não preservou a média na grade cartesiana")
            fixo.update(
                coeficientes_avaliados=coefs,
                coeficientes_projetados={chave: float(valor) for chave, valor in coefs_proj.items()},
                coeficientes_projetados_exatos={chave: str(valor) for chave, valor in coefs_proj.items()},
                coeficientes_projetados_normalizados=teoria_norm,
                coeficientes_empiricos=emp,
                coeficientes_empiricos_normalizados=emp_norm,
                f_bar_projetado=float(f_proj.mean()),
            )
            variantes[versao] = {
                "I_fixo": fixo, "I_efetivo": efetivo,
                "modelo_empirico": {
                    chave: ajuste[chave] for chave in ("coeficientes", "r2", "rmse", "mape", "condicao", "condicao_centralizada")
                },
            }
            for c in COEF_T:
                tabelas.append({
                    "imagem": id_im, "versao": versao, "I_fixo": I_fixo,
                    "termo": c, "f_bar": fixo["f_bar"], "T_bar_segundos": fixo["T_bar"],
                    "teoria_projetada": float(coefs_proj[c]), "teoria_projetada_exata": str(coefs_proj[c]),
                    "empirico_segundos": emp[c],
                    "teoria_normalizada": teoria_norm[c], "empirico_normalizado": emp_norm[c],
                })
            for (i, j), t in np.ndenumerate(T):
                n, k = int(N_GRADE[i, j]), int(K_GRADE[i, j])
                grade.append({
                    "imagem": id_im, "versao": versao, "n": n, "K": k,
                    "I_fixo": I_fixo, "I_efetivo": int(I_efetivo[i, j]),
                    "delta_final_C2": historico.numero(convergencia[im, versao, n, k]["delta_final"]),
                    "convergiu_C2": True,
                    "f_fixo": int(f_fixo[i, j]), "f_efetivo": int(f_efetivo[i, j]),
                    "T_medido_segundos": float(t), "T_ajustado_segundos": float(T_ajustado[i, j]),
                    "f_hat_fixo": float(f_hat[i, j]), "f_hat_efetivo": float(f_efetivo_hat[i, j]),
                    "T_hat": float(T_hat[i, j]), "T_hat_ajustado": float(T_ajustado[i, j] / fixo["T_bar_ajustado"]),
                    "residuo_normalizado_fixo": float(f_hat[i, j] - T_hat[i, j]),
                    "residuo_normalizado_efetivo": float(f_efetivo_hat[i, j] - T_hat[i, j]),
                    "erro_relativo_ajuste_C2": float((t - T_ajustado[i, j]) / t),
                })
            superf[versao] = {"I_fixo": f_fixo, "I_efetivo": f_efetivo, "tempo": T}
            graficos[id_im, versao] = I_fixo, f_hat, T_hat
        base, missao = (superf[versao] for versao in historico.VARIANTES)
        dados["imagens"][id_im] = {
            "imagem_historica": im,
            "I_referencia": I_fixo, "I_min": int(I_efetivo.min()), "I_max": int(I_efetivo.max()),
            "I_ordenados": sorted(map(int, I_efetivo.flat)),
            "variantes": variantes,
            "reducao": {chave: resumir_reducao(base[chave], missao[chave]) for chave in base},
        }
        for i, j in np.ndindex(N_GRADE.shape):
            ganhos.append({
                "imagem": id_im, "n": int(N_GRADE[i, j]), "K": int(K_GRADE[i, j]),
                "I_fixo": I_fixo, "I_efetivo": int(I_efetivo[i, j]),
                "delta_f_fixo": int(missao["I_fixo"][i, j] - base["I_fixo"][i, j]),
                "delta_f_efetivo": int(missao["I_efetivo"][i, j] - base["I_efetivo"][i, j]),
                "delta_T_segundos": float(missao["tempo"][i, j] - base["tempo"][i, j]),
                **{
                    f"reducao_{c}": float(1 - missao[c][i, j] / base[c][i, j])
                    for c in base
                },
            })
    return dados, tabelas, grade, ganhos, graficos


def executar(evidencias, json_missao, json_detalhes, saida):
    dados, tabelas, grade, ganhos, graficos = analisar(
        *historico.carregar_campanha(evidencias), ler_coeficientes(json_missao, json_detalhes),
    )
    saida.mkdir(parents=True, exist_ok=True)
    (saida / "analise_empirica.json").write_text(
        json.dumps(dados, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8",
    )
    escrever_csv(saida / "tabela3_coeficientes.csv", tabelas)
    escrever_csv(saida / "grade_normalizada.csv", grade)
    escrever_csv(saida / "reducao_por_configuracao.csv", ganhos)
    escrever_csv(saida / "tempos_gerador_oficial_I1_unrolling.csv", [
        {"n": linha["n"], "K": linha["K"], "tempo_medio": linha["T_medido_segundos"]}
        for linha in grade if linha["imagem"] == "I1" and linha["versao"] == "unrolling"
    ])
    limite = 0.2 + max(float(max(f.max(), T.max())) for _, f, T in graficos.values())
    faixa_residuos = max(float(np.abs(f - T).max()) for _, f, T in graficos.values())
    for (imagem, versao), (I_fixo, f_hat, T_hat) in graficos.items():
        plotar_tres_graficos(saida / "figuras" / imagem / versao, imagem, versao, I_fixo, f_hat, T_hat, limite, faixa_residuos)
        dados_versao = dados["imagens"][imagem]["variantes"][versao]
        print(
            f"{imagem} · {VERSOES[versao]} · I={I_fixo} | "
            f"MAE normalizado com I fixo {dados_versao['I_fixo']['desvio_abs_medio']:.6f} | "
            f"MAE com I efetivo {dados_versao['I_efetivo']['desvio_abs_medio']:.6f}"
        )
    print(f"{len(tabelas)} coeficientes, {len(grade)} células, {len(ganhos)} comparações e {3 * len(graficos)} figuras.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    resultados = RAIZ / "resultados"
    parser.add_argument("--json", type=Path, default=resultados / "foca_audit_resultado.json")
    parser.add_argument("--detalhes", type=Path, default=resultados / "foca_audit_detalhes.json")
    parser.add_argument("--evidencias", type=Path, default=RAIZ / "experimentos" / "evidencias_credito2")
    parser.add_argument("--saida", type=Path, default=resultados)
    args = parser.parse_args()
    try:
        executar(args.evidencias, args.json, args.detalhes, args.saida)
    except (OSError, ValueError, KeyError, TypeError) as erro:
        parser.exit(2, f"Falha no confronto analítico-empírico: {erro}\n")


if __name__ == "__main__":
    main()
