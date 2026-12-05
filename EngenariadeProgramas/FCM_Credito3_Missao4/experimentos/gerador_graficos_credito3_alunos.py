"""Gerador oficial configurado para a Anti-team, I1 e Loop Unrolling."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import cm
from matplotlib.lines import Line2D

# ==============================================================================
# 1. CONFIGURAÇÃO MANUAL DA EQUIPE
# ==============================================================================
# Equipe 10 — Anti-team, Missão 4 (Loop Unrolling), imagem I1.
# I fixo é a mediana das 15 configurações de I1 na campanha homologada.
ITERACOES_PADRAO = 14

# Coeficientes simbólicos extraídos pelo auditor AST + SymPy para fcm_missao.py.
COEF_MANUAIS = {
    "theta_nK2": {"c_iter": 15, "c_fixo": 0},
    "alpha0_nK": {"c_iter": 70, "c_fixo": 30},
    "beta0_n": {"c_iter": 27, "c_fixo": 61},
    "gamma0_K": {"c_iter": 28, "c_fixo": 0},
    "delta0_1": {"c_iter": 27, "c_fixo": 46},
}

GRADE_N_PADRAO = [256, 576, 1024, 2304, 4096]
GRADE_K_PADRAO = [2, 3, 4]

# Médias filtradas P5–P95 da coleta_unificada_20261104_v2, I1 / Unrolling.
# Linhas na ordem de GRADE_N_PADRAO e colunas na ordem de GRADE_K_PADRAO.
TEMPOS_CREDITO2_PADRAO = [
    [0.0032419118464391, 0.006089166575783, 0.0076122148076627],
    [0.0063333093077324, 0.0138083236527633, 0.0293455129615791],
    [0.0113352820382994, 0.0198077931919004, 0.0569378813468994],
    [0.0235224183455171, 0.0522315816152303, 0.0963549871924512],
    [0.0457216666156734, 0.1118324118069722, 0.2369929856160104],
]

# Ajuste histórico por mínimos quadrados com intercepto (segundos).
COEF_EXP_CREDITO2 = {
    "alpha_exp": 2.301814863949755e-05,
    "beta_exp": -3.7238812692909034e-05,
    "gamma_exp": -0.0042986676564442244,
    "delta_exp": 0.008439859181976594,
}


# ==============================================================================
# 2. FUNÇÕES DE PROCESSAMENTO, PONTE DE PROJEÇÃO (5 -> 4 TERMOS) E PLOTAGEM
# ==============================================================================
def carregar_coeficientes_foca(caminho_json, I_val):
    if I_val <= 0:
        raise ValueError("O número de iterações deve ser positivo.")
    if caminho_json is not None:
        with open(caminho_json, 'r', encoding='utf-8') as f:
            dados = json.load(f)
        cf = dados["coeficientes_f"]
        origem = f"JSON AST ({dados.get('arquivo_auditado', caminho_json)})"
    else:
        cf = COEF_MANUAIS
        origem = "Configuração Manual da Equipe (COEF_MANUAIS)"

    avaliados = {}
    for chave in COEF_MANUAIS:
        c_iter = cf[chave]["c_iter"]
        c_fixo = cf[chave]["c_fixo"]
        if type(c_iter) is not int or type(c_fixo) is not int:
            raise ValueError(f"Coeficiente F.O.C.A. inválido: {chave}")
        avaliados[chave] = c_iter * I_val + c_fixo

    if not any(avaliados.values()):
        raise ValueError("Todos os coeficientes F.O.C.A. avaliados estão zerados.")

    return avaliados, cf, origem


def carregar_tempos_csv(caminho_csv):
    with open(caminho_csv, encoding="utf-8-sig", newline="") as arquivo:
        separador = ";" if ";" in arquivo.readline() else ","
        arquivo.seek(0)
        dados = csv.DictReader(arquivo, delimiter=separador)
        coluna_k = "k" if "k" in (dados.fieldnames or []) else "K"
        tempos = {}
        for linha in dados:
            ponto = int(linha["n"]), int(linha[coluna_k])
            if ponto in tempos:
                raise ValueError(f"Configuração repetida no CSV: {ponto}")
            tempos[ponto] = float(linha["tempo_medio"].replace(",", "."))
    n_vals = np.asarray(GRADE_N_PADRAO)
    K_vals = np.asarray(GRADE_K_PADRAO)
    if tempos.keys() != {(n, K) for n in n_vals for K in K_vals}:
        raise ValueError("O CSV deve conter as 15 configurações da grade I1.")
    T_mat = np.array([[tempos[n, K] for K in K_vals] for n in n_vals])
    return n_vals, K_vals, T_mat


def processar_analise_comparativa(coefs_f, n_vals, K_vals, T_mat, I_val):
    N_grid, K_grid = np.meshgrid(n_vals, K_vals, indexing='ij')
    if T_mat.shape != N_grid.shape or not np.isfinite(T_mat).all() or (T_mat <= 0).any():
        raise ValueError("Matriz de tempos incompleta ou com valores inválidos.")

    theta  = coefs_f["theta_nK2"]
    alpha0 = coefs_f["alpha0_nK"]
    beta0  = coefs_f["beta0_n"]
    gamma0 = coefs_f["gamma0_K"]
    delta0 = coefs_f["delta0_1"]

    f_mat = (
        theta  * (N_grid * (K_grid ** 2)) +
        alpha0 * (N_grid * K_grid) +
        beta0  * N_grid +
        gamma0 * K_grid +
        delta0
    ).astype(float)

    if not np.isfinite(f_mat).all() or (f_mat <= 0).any():
        raise ValueError("Superfície analítica deve ter custos finitos e positivos.")
    f_bar = float(np.mean(f_mat))
    T_bar = float(np.mean(T_mat))

    f_hat = f_mat / f_bar
    T_hat = T_mat / T_bar

    c1, c0 = np.polyfit(K_vals, K_vals ** 2, 1)
    alpha_proj = alpha0 + c1 * theta
    beta_proj  = beta0  + c0 * theta
    gamma_proj = gamma0
    delta_proj = delta0
    T_ajustado = (
        COEF_EXP_CREDITO2["alpha_exp"] * N_grid * K_grid
        + COEF_EXP_CREDITO2["beta_exp"] * N_grid
        + COEF_EXP_CREDITO2["gamma_exp"] * K_grid
        + COEF_EXP_CREDITO2["delta_exp"]
    )

    return {
        "I": I_val,
        "N_grid": N_grid, "K_grid": K_grid,
        "f_mat": f_mat, "T_mat": T_mat,
        "f_bar": f_bar, "T_bar": T_bar,
        "T_bar_ajustado": float(np.mean(T_ajustado)),
        "f_hat": f_hat, "T_hat": T_hat,
        "c1": c1, "c0": c0,
        "proj": {
            "alpha_proj": alpha_proj,
            "beta_proj":  beta_proj,
            "gamma_proj": gamma_proj,
            "delta_proj": delta_proj,
        }
    }


def linhas_tabela3(res):
    """Coeficientes na ordem teoria bruta, tempo bruto, teoria e tempo normalizados."""
    for termo in ("alpha", "beta", "gamma", "delta"):
        proj = res["proj"][f"{termo}_proj"]
        exp = COEF_EXP_CREDITO2[f"{termo}_exp"]
        yield termo, proj, exp, proj / res["f_bar"], exp / res["T_bar"]


def imprimir_relatorio_tabela3(coefs_f, cf_simb, origem, n_vals, K_vals, res, I_val):
    n_bar = float(np.mean(n_vals))
    K_bar = float(np.mean(K_vals))
    K2_bar = float(np.mean(K_vals ** 2))
    f_bar = res["f_bar"]
    T_bar = res["T_bar"]

    theta  = coefs_f["theta_nK2"]
    alpha0 = coefs_f["alpha0_nK"]
    beta0  = coefs_f["beta0_n"]
    gamma0 = coefs_f["gamma0_K"]
    delta0 = coefs_f["delta0_1"]

    print("=" * 94)
    print(f"  RELATÓRIO DE NORMALIZAÇÃO PELA MÉDIA E PONTE DE PROJEÇÃO (I = {I_val})")
    print(f"  Anti-team · I1 · Loop Unrolling | Fonte F.O.C.A.: {origem}")
    print("=" * 94)
    print(f"  Grade de n             : {n_vals.tolist()} -> Média n_bar = {n_bar:.1f}")
    print(f"  Grade de K             : {K_vals.tolist()} -> Média K_bar = {K_bar:.2f} | (K^2)_bar = {K2_bar:.2f}")
    print(f"  Custo Médio F.O.C.A.   : f_bar = {f_bar:,.2f} primitivas")
    print(f"  Tempo médio medido     : {T_bar:.9f} s")
    print(f"  Tempo médio ajustado   : {res['T_bar_ajustado']:.9f} s")
    print("-" * 94)
    print("  1. PARTICIPAÇÃO MÉDIA DOS 5 TERMOS REAIS NA GRADE EXPERIMENTAL:")
    p_theta = (theta * n_bar * K2_bar) / f_bar * 100
    p_alpha = (alpha0 * n_bar * K_bar) / f_bar * 100
    p_beta  = (beta0 * n_bar) / f_bar * 100
    p_gamma = (gamma0 * K_bar) / f_bar * 100
    p_delta = (delta0) / f_bar * 100
    print(f"     * theta  (n*K^2) = {theta:>8d}  | Peso Médio na Grade: {p_theta:>8.4f}%")
    print(f"     * alpha0 (n*K)   = {alpha0:>8d}  | Peso Médio na Grade: {p_alpha:>8.4f}%")
    print(f"     * beta0  (n)     = {beta0:>8d}  | Peso Médio na Grade: {p_beta:>8.4f}%")
    print(f"     * gamma0 (K)     = {gamma0:>8d}  | Peso Médio na Grade: {p_gamma:>8.4f}%")
    print(f"     * delta0 (1)     = {delta0:>8d}  | Peso Médio na Grade: {p_delta:>8.4f}%")
    print(f"     * SOMA TOTAL     = {p_theta + p_alpha + p_beta + p_gamma + p_delta:>8.4f}%")

    print("-" * 94)
    print(f"  2. TABELA 3 — PONTE DE PROJEÇÃO ANALÍTICA (5 -> 4 TERMOS: K^2 ~ {res['c1']:.2f}*K {res['c0']:+.2f}):")
    print(f"  {'Termo':<10} | {'Teoria bruta':>16} | {'Empírico bruto (s)':>18} | {'Teoria normalizada':>18} | {'Empírico normalizado':>20}")
    print("  " + "-" * 90)
    for termo, teoria, empirico, teoria_norm, empirico_norm in linhas_tabela3(res):
        print(f"  {termo:<10} | {teoria:>16.6f} | {empirico:>18.10e} | {teoria_norm:>18.10e} | {empirico_norm:>20.10e}")

    desvio_abs_medio = float(np.mean(np.abs(res["f_hat"] - res["T_hat"])))
    print("-" * 94)
    print(f"  Desvio absoluto médio normalizado |f_hat - T_hat|: {desvio_abs_medio:.6f} (adimensional)")
    print("=" * 94)


def plotar_tres_graficos(n_vals, K_vals, res, prefixo_saida=""):
    f_hat = res["f_hat"]
    T_hat = res["T_hat"]
    N_grid = res["N_grid"]
    K_grid = res["K_grid"]
    I_val = res["I"]
    limite = 1.05 * max(f_hat.max(), T_hat.max())

    cores_K = ['#1f77b4', '#d62728', '#2ca02c', '#9467bd', '#ff7f0e']
    cores_n = ['#0072B2', '#D55E00', '#009E73', '#CC79A7', '#514626']
    rotulo_y = r'Valor normalizado pela média ($\hat{f}=f/\bar{f}$ e $\hat{T}=T/\bar{T}$)'

    plt.figure(figsize=(8.5, 5.2), dpi=150)
    for j, k_val in enumerate(K_vals):
        cor = cores_K[j % len(cores_K)]
        plt.plot(n_vals, f_hat[:, j], linestyle='-', marker='o', color=cor, linewidth=2.0,
                 label=rf'Teoria F.O.C.A. $\hat{{f}}(n, K={k_val})$')
        plt.plot(n_vals, T_hat[:, j], linestyle='--', marker='s', color=cor, linewidth=1.6, alpha=0.85,
                 label=rf'Medido Créd. 2 $\hat{{T}}(n, K={k_val})$')

    plt.axhline(1.0, color='gray', linestyle=':', linewidth=1.0, label='Média da Grade ($1,0$)')
    plt.title(f'Figura 1 — I1 / Loop Unrolling, cortes em $n$ (I = {I_val})', fontsize=11, fontweight='bold')
    plt.xlabel('Número de Pixels da Imagem ($n$)', fontsize=10)
    plt.ylabel(rotulo_y, fontsize=10)
    plt.xticks(n_vals)
    plt.ylim(0, limite)
    plt.grid(True, linestyle=':', alpha=0.6)
    plt.legend(fontsize=8.5, ncol=2)
    plt.tight_layout()
    arq1 = f"{prefixo_saida}fig1_curvas_2D_por_K.png"
    plt.savefig(arq1)
    plt.close()

    plt.figure(figsize=(8.5, 5.2), dpi=150)
    for i, n_val in enumerate(n_vals):
        cor = cores_n[i % len(cores_n)]
        plt.plot(K_vals, f_hat[i, :], linestyle='-', marker='o', color=cor, linewidth=2.0,
                 label=rf'Teoria F.O.C.A. $\hat{{f}}(n={n_val}, K)$')
        plt.plot(K_vals, T_hat[i, :], linestyle='--', marker='^', color=cor, linewidth=1.6, alpha=0.85,
                 label=rf'Medido Créd. 2 $\hat{{T}}(n={n_val}, K)$')

    plt.axhline(1.0, color='gray', linestyle=':', linewidth=1.0)
    plt.xticks(K_vals)
    plt.title(f'Figura 2 — I1 / Loop Unrolling, cortes em $K$ (I = {I_val})', fontsize=11, fontweight='bold')
    plt.xlabel('Número de Clusters ($K$)', fontsize=10)
    plt.ylabel(rotulo_y, fontsize=10)
    plt.ylim(0, limite)
    plt.grid(True, linestyle=':', alpha=0.6)
    plt.legend(fontsize=8.0, ncol=2)
    plt.tight_layout()
    arq2 = f"{prefixo_saida}fig2_curvas_2D_por_n.png"
    plt.savefig(arq2)
    plt.close()

    fig = plt.figure(figsize=(12, 5.2), dpi=150)
    ax1 = fig.add_subplot(1, 2, 1, projection='3d')
    ax1.plot_surface(N_grid / 1000.0, K_grid, f_hat, cmap=cm.Blues, alpha=0.65, edgecolor='navy', linewidth=0.5)
    ax1.scatter(N_grid / 1000.0, K_grid, T_hat, color='crimson', s=30, depthshade=False)
    ax1.plot_wireframe(N_grid / 1000.0, K_grid, T_hat, color='crimson', linestyle='--', linewidth=1.2)
    ax1.set_title(f'Figura 3 — I1 / Loop Unrolling, superfícies (I = {I_val})', fontsize=10, fontweight='bold')
    ax1.set_xlabel(r'$n$ ($\times 10^3$ pixels)', fontsize=9)
    ax1.set_ylabel('Clusters ($K$)', fontsize=9)
    ax1.set_zlabel('Valor normalizado', fontsize=9)
    ax1.set_zlim(0, limite)
    ax1.set_xticks([0, 1, 2, 3, 4])
    ax1.set_yticks(K_vals)
    ax1.legend(handles=[
        Line2D([], [], color='navy', label=r'$\hat{f}$ analítico'),
        Line2D([], [], color='crimson', linestyle='--', marker='o', label=r'$\hat{T}$ medido'),
    ], loc='upper left', fontsize=9)

    ax2 = fig.add_subplot(1, 2, 2)
    residuos = f_hat - T_hat
    escala = max(0.05, np.max(np.abs(residuos)))
    im = ax2.imshow(residuos, cmap='RdBu_r', aspect='auto', origin='lower',
                    vmin=-escala, vmax=escala)
    ax2.set_xticks(range(len(K_vals)))
    ax2.set_xticklabels([f"K={k}" for k in K_vals])
    ax2.set_yticks(range(len(n_vals)))
    ax2.set_yticklabels([f"n={n_v}" for n_v in n_vals])
    for i in range(len(n_vals)):
        for j in range(len(K_vals)):
            valor = residuos[i, j]
            cor = 'white' if abs(valor) > 0.63 * escala else 'black'
            ax2.text(j, i, f"{valor:+.3f}", ha='center', va='center', color=cor, fontsize=8.5, fontweight='bold')
    ax2.set_title(r'Mapa de resíduos normalizados ($\hat{f}-\hat{T}$)', fontsize=10, fontweight='bold')
    ax2.set_xlabel('Número de Clusters ($K$)', fontsize=9)
    ax2.set_ylabel('Tamanho da Imagem ($n$)', fontsize=9)
    fig.colorbar(im, ax=ax2, label='Diferença adimensional')

    plt.tight_layout()
    arq3 = f"{prefixo_saida}fig3_superficie_3D_foca.png"
    plt.savefig(arq3)
    plt.close()

    print(f"[GRÁFICOS GERADOS COM SUCESSO]:\n  1) {arq1}\n  2) {arq2}\n  3) {arq3}")
    return [arq1, arq2, arq3]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gerador de Gráficos — Crédito 3 (F.O.C.A.)")
    parser.add_argument("--json", type=Path, help="JSON opcional com os coeficientes da auditoria F.O.C.A.")
    parser.add_argument("--csv", type=Path, help="CSV opcional com as médias medidas de I1/Unrolling")
    parser.add_argument("--iteracoes", type=int, default=ITERACOES_PADRAO, help="I avaliado no polinômio (padrão: mediana histórica 14)")
    parser.add_argument("--prefixo", default="", help="Prefixo opcional para os nomes das figuras PNG")
    args = parser.parse_args()

    try:
        coefs_f, cf_simb, origem = carregar_coeficientes_foca(args.json, args.iteracoes)
        n_vals = np.array(GRADE_N_PADRAO, dtype=int)
        K_vals = np.array(GRADE_K_PADRAO, dtype=int)
        T_mat = np.array(TEMPOS_CREDITO2_PADRAO, dtype=float)
        if args.csv is not None:
            n_vals, K_vals, T_mat = carregar_tempos_csv(args.csv)
            if not np.allclose(T_mat, TEMPOS_CREDITO2_PADRAO, rtol=0, atol=1e-15):
                raise ValueError("O CSV não corresponde às médias históricas de I1/Unrolling.")
        res = processar_analise_comparativa(coefs_f, n_vals, K_vals, T_mat, args.iteracoes)
        imprimir_relatorio_tabela3(coefs_f, cf_simb, origem, n_vals, K_vals, res, args.iteracoes)
        plotar_tres_graficos(n_vals, K_vals, res, args.prefixo)
    except (OSError, KeyError, TypeError, ValueError) as erro:
        parser.exit(2, f"Falha no gerador configurado: {erro}\n")
