"""Cria um ZIP Overleaf novo com todas as dependências do LaTeX atual."""
import argparse
import re
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parent
REPORT=ROOT/'relatorio'
MAIN=REPORT/'FCM_AntiTeam.tex'


def dependencias():
    """Resolve somente os inputs e gráficos efetivamente referenciados."""
    arquivos={MAIN}
    pendentes=[MAIN]
    while pendentes:
        fonte=pendentes.pop()
        text=fonte.read_text()
        for name in re.findall(r'\\input\{([^}]+)\}',text):
            path=REPORT/name
            if not path.suffix:path=path.with_suffix('.tex')
            if path not in arquivos:
                arquivos.add(path);pendentes.append(path)
        for name in re.findall(r'\\includegraphics(?:\[[^]]*\])?\{([^}]+)\}',text):
            candidatos=[REPORT/name,REPORT/'figuras_unificada'/name]
            path=next((p for p in candidatos if p.is_file()),None)
            if path is None:raise FileNotFoundError(name)
            arquivos.add(path)
    for path in arquivos:
        if not path.is_file():raise FileNotFoundError(path)
        path.resolve().relative_to(REPORT.resolve())
    return sorted(arquivos)


def empacotar(destino):
    arquivos=dependencias()
    # Não substitui o ZIP antigo nem outra revisão já preparada.
    with zipfile.ZipFile(destino,'x',zipfile.ZIP_DEFLATED) as pacote:
        for arquivo in arquivos:
            pacote.write(arquivo,arquivo.relative_to(REPORT).as_posix())
    with zipfile.ZipFile(destino) as pacote:
        assert pacote.testzip() is None
        assert set(pacote.namelist())=={p.relative_to(REPORT).as_posix() for p in arquivos}
    print(f'{destino}: {len(arquivos)} dependencias; selecione FCM_AntiTeam.tex e pdfLaTeX no Overleaf.')
    return arquivos


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--saida',type=Path,default=ROOT/'submissao_overleaf_unificada_20261104.zip')
    empacotar(p.parse_args().saida)
