import json, sys
sys.path.insert(0,'.')
import model
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
fp='/usr/share/fonts/truetype/nanum/NanumGothic.ttf'; fm.fontManager.addfont(fp)
plt.rcParams.update({'font.family':'NanumGothic','font.size':10,'axes.spines.top':False,'axes.spines.right':False,
 'axes.edgecolor':'#c2c2c2','axes.labelcolor':'#666','xtick.color':'#666','ytick.color':'#666','axes.grid':True,'grid.color':'#e7e7e7','grid.linewidth':0.6,'axes.unicode_minus':False})
COL={'A':'#257de0','B':'#f47230','C':'#00b894'}
NAME={'A':'A 분배 없음','B':'B 토큰세→전 국민 균등','C':'C 토큰세→하위 50% 집중'}
res={s:model.run(s) for s in 'ABC'}
X=model.YEARS
def line(ax,key,f,title,unit,pot=False,ylim=None):
    for s in 'ABC':
        ys=[f(r) for r in res[s]]
        ax.plot(X,ys,color=COL[s],lw=2,label=NAME[s])
        ax.annotate(f'{ys[-1]:.0f}',(X[-1],ys[-1]),xytext=(4,0),textcoords='offset points',va='center',fontsize=8.5,color='#191919')
    if pot:
        ys=[r['ypot'] for r in res['A']]; ax.plot(X,ys,color='#9c9c9c',lw=1.5,ls='--',label='잠재 GDP')
    ax.set_title(title,loc='left',fontsize=11,fontweight='bold',color='#191919'); ax.set_ylabel(unit)
    if ylim: ax.set_ylim(*ylim)
    ax.set_xlim(2027,2132)
fig,axs=plt.subplots(3,2,figsize=(11,12.5))
line(axs[0,0],'Y',lambda r:r['Y'],'① 실제 GDP와 잠재 GDP','2027년=100',pot=True)
line(axs[0,1],'u',lambda r:r['u']*100,'② 가동률(실제/잠재)','%',ylim=(40,105))
line(axs[1,0],'low',lambda r:r['YD'][0]/res['A'][0]['YD'][0]*100,'③ 하위 50% 가처분소득','2027년=100')
line(axs[1,1],'top',lambda r:r['YD'][2]/sum(r['YD'])*100,'④ 상위 10%의 가처분소득 비중','%')
line(axs[2,0],'debt',lambda r:r['debt']/r['Y']*100,'⑤ 정부부채 / GDP','%')
line(axs[2,1],'gbal',lambda r:r['gbal']/r['Y']*100,'⑥ 정부 수지 / GDP','%')
h,l=axs[0,0].get_legend_handles_labels()
fig.legend(h,l,loc='upper center',ncol=4,frameon=False,fontsize=10,bbox_to_anchor=(0.5,1.0))
fig.tight_layout(rect=(0,0,1,0.97)); fig.savefig('chart_main.png',dpi=160)
# sectoral balances small multiples
fig,axs=plt.subplots(1,3,figsize=(11,3.6),sharey=True)
SC={'가계':'#6a4ce2','기업':'#f2a600','정부':'#008a17'}
for ax,s in zip(axs,'ABC'):
    for k,f in [('가계',lambda r:r['hbal']),('기업',lambda r:r['fnl']),('정부',lambda r:r['gbal'])]:
        ys=[f(r)/r['Y']*100 for r in res[s]]; ax.plot(X,ys,lw=2,color=SC[k],label=k); ax.annotate(f'{k} {ys[-1]:.1f}',(X[-1],ys[-1]),xytext=(3,0),textcoords='offset points',va='center',fontsize=8,color='#191919')
    ax.set_xlim(2027,2150); ax.axhline(0,color='#c2c2c2',lw=1); ax.set_title(NAME[s],loc='left',fontsize=10.5,fontweight='bold')
axs[0].set_ylabel('GDP 대비 %'); h,l=axs[0].get_legend_handles_labels()
fig.legend(h,l,loc='upper center',ncol=3,frameon=False,bbox_to_anchor=(0.5,1.02)); fig.tight_layout(rect=(0,0,1,0.93)); fig.savefig('chart_sector.png',dpi=160)
# sensitivity
sens=[]
for tau in (0.2,0.3,0.4,0.5,0.6):
    r=model.run('B',tau=tau); x=r[2075-2027]; mn=min(z['u'] for z in r)
    ex=max(z['excess']/z['ypot'] for z in r)
    sens.append((tau,mn*100,x['TR']/x['Y']*100,x['debt']/x['Y']*100,r[-1]['debt']/r[-1]['Y']*100,ex*100))
json.dump({'sens':sens},open('sens.json','w'))
# table rows
rows={}
for s in 'ABC':
    rows[s]=[]
    for yr in (2027,2035,2045,2055,2075,2100,2126):
        r=res[s][yr-2027]; Y=r['Y']
        rows[s].append(dict(yr=yr,Y=Y,u=r['u']*100,sl=r['sl']*100,C=r['C']/Y*100,I=r['I']/Y*100,
          hyd=sum(r['YD'])/Y*100,hbal=r['hbal']/Y*100,atp=r['atp']/Y*100,fnl=r['fnl']/Y*100,
          rev=r['rev']/Y*100,tok=r['rev_tok']/Y*100,G=r['G']/Y*100,TR=r['TR']/Y*100,OT=r['OT']/Y*100,intr=r['intr']/Y*100,gbal=r['gbal']/Y*100,debt=r['debt']/Y*100,
          low=r['YD'][0]/res['A'][0]['YD'][0]*100,mid=r['YD'][1]/res['A'][0]['YD'][1]*100,top=r['YD'][2]/res['A'][0]['YD'][2]*100,ex=r['excess']/r['ypot']*100))
json.dump(rows,open('rows.json','w'),ensure_ascii=False)
for s in 'ABC':
    for x in rows[s]: print(s,{k:round(v,1) for k,v in x.items()})
print(sens)
