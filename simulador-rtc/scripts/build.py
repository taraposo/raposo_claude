import sqlite3,glob,os,re,sys
repo=sys.argv[1]; out=sys.argv[2]
if os.path.exists(out): os.remove(out)
d=repo+'/flyway/sql/'
files=[d+'criacao/B0001__sistema_tributario_completo.sql']
v=glob.glob(d+'manutencao/V*.sql'); v.sort(key=lambda f:int(re.match(r'V(\d+)',os.path.basename(f)).group(1)))
files+=v
c=sqlite3.connect(out); c.execute("PRAGMA foreign_keys=OFF")
for f in files:
    try: c.executescript(open(f,encoding="utf-8").read().replace("PRAGMA foreign_keys = ON","").replace("PRAGMA foreign_keys=ON","")); c.execute("PRAGMA foreign_keys=OFF")
    except Exception as e: print('ERR',os.path.basename(f),e)
c.commit()
for (n,) in c.execute("select name from sqlite_master where type='table'"): print(n, c.execute(f'select count(*) from "{n}"').fetchone()[0])
