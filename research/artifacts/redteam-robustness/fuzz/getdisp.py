import sys,pickle,os
sys.path.insert(0,'.')
import build_addmul,build_mulnn,build_divider
out={}
os.makedirs('rebuilt',exist_ok=True)
for n in (8,20,50): out[('addmul',n)]=build_addmul.build_font(n,f'rebuilt/addmul{n}.ttf')
for n in (3,5,10,20,30): out[('mulnn',n)]=build_mulnn.build_font(n,f'rebuilt/mulnn{n}.ttf')
for n in (5,8,20,50,120): out[('div',n)]=build_divider.build_font(n,f'rebuilt/div{n}.ttf')
pickle.dump(out,open('disp.pkl','wb'))
