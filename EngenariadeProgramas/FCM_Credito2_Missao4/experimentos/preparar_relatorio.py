"""Prepara tabelas e copia PNGs da campanha homologada; não mede nem altera dados."""
from pathlib import Path
import hashlib
import json
import shutil
import sys
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experimentos.verificar_campanha import verificar
DATA=ROOT/'resultados/coleta_unificada_20261104_v2'
REPORT=ROOT/'relatorio'


def numero(x, casas=6):
    return f'{x:.{casas}f}'.replace('.',',')


def preparar():
    verificar(DATA)
    s=pd.read_csv(DATA/'resultados_foca_aluno.csv',sep=';',decimal=',')
    c=pd.read_csv(DATA/'comparacao.csv',sep=';',decimal=',')
    assert len(s)==90 and s.homologada.all() and len(c)==45 and c.comparacao_homologada.all()
    out=REPORT/'figuras_unificada';out.mkdir(exist_ok=True)
    provenance={}
    def copiar(source,name):
        target=out/name;shutil.copy2(source,target)
        provenance[str(target.relative_to(ROOT))]=dict(origem=str(source.relative_to(ROOT)),sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    for i in range(1,4):
        folder=DATA/f'imagem_{i:02}'
        for version in ['baseline','unrolling']:
            for source,suffix in [('relatorio_complexidade.png','2d'),('superficie_3d_foca.png','3d')]:
                copiar(folder/version/source,f'i{i}_{version}_{suffix}.png')
        copiar(folder/'comparacao_tempos_reducao.png',f'i{i}_comparacao.png')
    copiar(DATA/'imagem_02/baseline/residuos.png','i2_baseline_residuos.png')
    copiar(DATA/'imagem_01/entrada_32.png','i1_entrada32.png')
    copiar(DATA/'imagem_01/baseline/visual_32_k3/segmentada.png','i1_baseline_segmentada32_k3.png')
    rows=['% Gerado por experimentos/preparar_relatorio.py; não editar números manualmente.']
    def command(name,text): rows.append('\\newcommand{\\'+name+'}{'+text+'}')
    stability=[];models=[];gains=[];comparison=[];rawcv=[];meansn=[];meansk=[]
    for (image,version),g in s.groupby(['imagem_id','variante']):
        name=f"I{int(image[-2:])}/{'Puro' if version=='baseline' else 'Unrolling'}"
        stability.append(f'{name} & 15/15 & {numero(g.CV.max())} & {numero(g.CV_bruto.max())} & {g.I.min()}--{g.I.max()} \\\\')
        meta=json.loads((DATA/image/version/'ajuste.json').read_text())
        co=meta['coeficientes']; vals=[f'{co[k]:.4e}'.replace('.',',') for k in ['alpha','beta','gamma','delta']]
        models.append(name+' & '+' & '.join(vals)+f" & {numero(meta['r2'],4)} & {numero(100*meta['erro_relativo_maximo'],2)} \\\\")
    for image,g in c.groupby('imagem_id'):
        name='I'+str(int(image[-2:]));gains.append(f'{name} & 15/15 & {numero(g.reducao_percentual.min(),2)}--{numero(g.reducao_percentual.max(),2)} & {numero(g.reducao_percentual.mean(),4)} & {numero(g.speedup.min(),4)}--{numero(g.speedup.max(),4)} \\\\')
        for n,k in [(256,2),(1024,3),(4096,4)]:
            x=g[(g.n==n)&(g.k==k)].iloc[0]
            comparison.append(f'{name} & {n} & {k} & {int(x.I_baseline)} & {numero(x.tempo_medio_baseline)} & {numero(x.tempo_medio_unrolling)} & {numero(x.speedup,4)} & {numero(x.reducao_percentual,2)} \\\\')
    for x in s[s.CV_bruto>=.15].itertuples():
        name=f"I{int(x.imagem_id[-2:])}/{'Puro' if x.variante=='baseline' else 'Unrolling'}"
        rawcv.append(f'{name} & {x.n} & {x.k} & {numero(x.CV_bruto)} & {numero(x.CV)} \\\\')
    for n,g in c.groupby('n'):meansn.append(f'{n} & {numero(g.reducao_percentual.mean(),4)} \\\\')
    for k,g in c.groupby('k'):meansk.append(f'{k} & {numero(g.reducao_percentual.mean(),4)} \\\\')
    for name,value in [('LinhasEstabilidade',stability),('LinhasModelos',models),('LinhasGanhos',gains),('LinhasComparacao',comparison),('LinhasCVBruto',rawcv),('LinhasMediaN',meansn),('LinhasMediaK',meansk)]:command(name,'\n'+'\n'.join(value)+'\n')
    command('CVMaximo',numero(s.CV.max()))
    (REPORT/'dados_unificada.tex').write_text('\n'.join(rows)+'\n')
    (REPORT/'origem_figuras_unificada.json').write_text(json.dumps(provenance,indent=2,ensure_ascii=False)+'\n')
    print(f'{len(provenance)} PNGs copiados sem alterações; tabelas geradas dos CSVs/JSONs homologados.')


if __name__=='__main__':preparar()
