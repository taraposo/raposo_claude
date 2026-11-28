import sqlite3,json,sys
c=sqlite3.connect(sys.argv[1]); out=sys.argv[2]
cls=[]
for r in c.execute("""select c.CLTR_ID,c.CLTR_CD,c.CLTR_DESCRICAO,s.SITR_CD,s.SITR_DESCRICAO,c.CLTR_TIPO_ALIQUOTA,c.CLTR_NOMENCLATURA,c.CLTR_ANEXO,
 (select PERE_VALOR from PERCENTUAL_REDUCAO p where p.PERE_CLTR_ID=c.CLTR_ID and p.PERE_TBTO_ID=2 and p.PERE_FIM_VIGENCIA is null order by PERE_INICIO_VIGENCIA desc limit 1),
 (select PERE_VALOR from PERCENTUAL_REDUCAO p where p.PERE_CLTR_ID=c.CLTR_ID and p.PERE_TBTO_ID=3 and p.PERE_FIM_VIGENCIA is null order by PERE_INICIO_VIGENCIA desc limit 1),
 c.CLTR_IN_APROPRIACAO_CREDITOS_ADQUIRENTES_CBS, c.CLTR_CREDITO_OPERACAO_ANTECEDENTE
 from CLASSIFICACAO_TRIBUTARIA c join SITUACAO_TRIBUTARIA s on s.SITR_ID=c.CLTR_SITR_ID
 where c.CLTR_FIM_VIGENCIA is null order by c.CLTR_CD"""):
    cls.append(dict(id=r[0],cd=r[1],d=r[2].strip(),cst=r[3],cstd=r[4],tipo=r[5],nom=r[6],anexo=r[7],rCBS=r[8],rIBS=r[9],cred=r[10],ant=r[11]))
ids={x['id']:x['cd'] for x in cls}
ncm=[]
exc={}
for a,b in c.execute("select ENCM_NCMA_ID,ENCM_NCM_CD from EXCECAO_NCM_APLICAVEL where ENCM_FIM_VIGENCIA is null"): exc.setdefault(a,[]).append(b)
for i,cd,cl in c.execute("select NCMA_ID,NCMA_NCM_CD,NCMA_CLTR_ID from NCM_APLICAVEL where NCMA_FIM_VIGENCIA is null"):
    if cl in ids: ncm.append([cd,ids[cl],exc.get(i,[])])
nbs={}
for cd,cl in c.execute("select NBSA_NBS_CD,NBSA_CLTR_ID from NBS_APLICAVEL where NBSA_FIM_VIGENCIA is null"):
    if cl in ids: nbs.setdefault(cd,[]).append(ids[cl])
ncmd={a:b for a,b in c.execute("select NCM_CD,NCM_DESCRICAO from NCM where NCM_FIM_VIGENCIA is null or NCM_FIM_VIGENCIA>='2026-11-28'")}
nbsd={a:b for a,b in c.execute("select NBS_CD,NBS_DESCRICAO from NBS where NBS_FIM_VIGENCIA is null or NBS_FIM_VIGENCIA>='2026-11-28'")} if c.execute("select count(*) from sqlite_master where name='NBS'").fetchone()[0] else {}
ver=c.execute("select * from VERSAO_BASE_DADO order by 1 desc limit 1").fetchone()
json.dump(dict(versao=ver,cls=cls,ncm=ncm,nbs=nbs,ncmd=ncmd,nbsd=nbsd),open(out,'w'),ensure_ascii=False)
print(len(cls),len(ncm),len(nbs),len(ncmd),len(nbsd),ver)
from collections import Counter
print(Counter((x['tipo'],x['rCBS'],x['rIBS']) for x in cls).most_common(30))
print(ncm[:3],[x for x in ncm if x[2]][:3]); print(list(nbs.items())[:5]); print(list(ncmd.items())[:5]); print(list(nbsd.items())[:3])
