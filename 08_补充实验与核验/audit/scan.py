from pathlib import Path
import os,sys,subprocess,hashlib,collections
w=Path(__file__).resolve().parent
if __name__=='__main__':
 n=collections.Counter()
 with open(w/'files','w',encoding='utf8') as f, open(w/'folders','w',encoding='utf8') as g:
  for p,d,files in os.walk('.'):
   p=p.replace('\\','/')[2:]
   if '.git' in d or '.git' in files:
    def git(*args): return subprocess.run(['git','-C',p or '.',*args],capture_output=True,encoding='utf8',errors='replace').stdout.strip()
    print(p,git('rev-parse','HEAD'),git('rev-list','--count','--all'),flush=True)
   d[:]=[q for q in d if q not in {'.git','node_modules','__pycache__','.venv','venv','site-packages','.pytest_cache','oe_audit_1228','03_实验体系重构'}]
   g.write(p+'\n')
   n[p.split('/')[0]]+=len(files)
   for q in files: f.write((p+'/' if p else '')+q+'\n')
 print(n)
 with open(w/'pre.sha','w',encoding='utf8') as f:
  for path in Path('OE_Paper/00_当前论文').rglob('*'):
   if path.is_file() and '03_实验体系重构' not in str(path): f.write(hashlib.file_digest(path.open('rb'),'sha256').hexdigest()+' '+path.as_posix()+'\n' if hasattr(hashlib,"file_digest") else hashlib.sha256(path.read_bytes()).hexdigest()+' '+path.as_posix()+'\n')

