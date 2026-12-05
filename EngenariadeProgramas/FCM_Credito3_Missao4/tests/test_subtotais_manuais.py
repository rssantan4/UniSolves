"""Confronto dos blocos completos com a memória independente de cálculo."""

import json
from pathlib import Path

import pytest

from auditor.contagem import I, K, n, Vetor, auditar_arquivo
from auditor.exportacao import detalhar


RAIZ = Path(__file__).resolve().parents[1]
BASE = {
    "A0": Vetor(0, 0, 11),
    "A1": Vetor(4*n + 1, n + 1, 9*n + 7),
    "A2": Vetor(5*n*K + 3*n + 1, 3*n*K + 3*n + 1, 13*n*K + 19*n + 7),
    "A3": Vetor(n*K + 3*n + 1, 2*n*K + 2*n + 1, 6*n*K + 17*n + 7),
    "B0": Vetor(I + 1, 2*I + 1, 5*I + 6),
    "B1": Vetor(13*n*K + 10*K + 1, 5*n*K + 9*K + 1, 27*n*K + 35*K + 7) * I,
    "B2": Vetor(6*n*K**2 + 20*n*K + 5*n + 1, 2*n*K**2 + 11*n*K + 3*n + 1,
                7*n*K**2 + 46*n*K + 19*n + 8) * I,
}


@pytest.mark.parametrize("nome", ["FCM_PURO_v3.py", "fcm_missao.py"])
def test_sete_subtotais_manuais(nome):
    auditoria = auditar_arquivo(RAIZ / "src" / nome)
    esperado = BASE.copy()
    if nome == "fcm_missao.py":
        gestao = Vetor(4, 4, 18)
        esperado["B1"] -= gestao * (I*n*K + I*K)
        esperado["B2"] -= gestao * (I*n*K)
    mapa = json.loads((RAIZ / "auditor/mapa_blocos.json").read_text(encoding="utf-8"))
    detalhes, _ = detalhar(auditoria, mapa["por_sha256"])
    assert detalhes["blocos"] == {
        bloco: [str(componente) for componente in vetor]
        for bloco, vetor in esperado.items()
    }
