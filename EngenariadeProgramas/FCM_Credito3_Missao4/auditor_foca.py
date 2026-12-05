"""Audita dois arquivos Python externos e exporta os cálculos F.O.C.A."""

import argparse
import json
from pathlib import Path
import sys

from auditor.contagem import ErroAuditoria, auditar_arquivo
from auditor.exportacao import exportar


RAIZ = Path(__file__).resolve().parent


def procurar(caminho: Path) -> Path:
    if caminho.parent == Path(".") and not caminho.is_file():
        candidato = RAIZ / "src" / caminho
        if candidato.is_file():
            return candidato
    return caminho


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=Path("FCM_PURO_v3.py"))
    parser.add_argument("--missao", type=Path, default=Path("fcm_missao.py"))
    parser.add_argument("--saida", type=Path, default=Path("."), help="diretório de exportação")
    parser.add_argument("--funcao", default="fcm_processar_imagem", help="função de nível superior")
    args = parser.parse_args(argv)
    try:
        base = auditar_arquivo(procurar(args.base), args.funcao)
        missao = auditar_arquivo(procurar(args.missao), args.funcao)
        mapa = json.loads((RAIZ / "auditor" / "mapa_blocos.json").read_text(encoding="utf-8"))
        sys.stdout.write(exportar(base, missao, args.saida, mapa))
    except (ErroAuditoria, OSError, SyntaxError) as erro:
        parser.exit(2, f"Erro de auditoria: {erro}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
