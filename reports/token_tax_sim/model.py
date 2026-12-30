import math, json
YEARS=list(range(2027,2127))
# ===== 가정 =====
G0=0.01; AI_BOOST=0.6; MID,STEEP=2045,0.15      # 생산성: 기본 1%/년 + AI 보급 시 수준 2배
SL0,SL_DROP=0.60,0.20                           # 노동소득분배율 60%→30%
TW=0.20; TD=0.20; TC=0.21; R=0.02              # 근로·배당 소득세, 법인세, 국채금리
RET=0.5; INV=None                               # 세후이익 유보율, 투자율(기준연도 보정)
GSH=0.17; OLDTR=0.10; PHI=0.05; GFLOOR=0.10     # 정부지출·기존 이전지출(연금 등) 잠재GDP 대비, 재정준칙
POP=[0.5,0.4,0.1]; WAGE_SH=[0.25,0.55,0.20]; DIV_SH=[0.0,0.20,0.80]
MPC=[0.95,0.80,0.45]; MPW=[0.03,0.03,0.02]; W0=[12,108,280]; DEBT0=100.0
ADAPT=True
def adopt(y): return 1/(1+math.exp(-STEEP*(y-MID)))
def run(scn, tau=0.40, inv=None, _probe=False):
    inv = inv if inv is not None else INVC
    a0=adopt(YEARS[0]); ypot=100.0; W=W0[:]; debt=DEBT0; u_prev=1.0; out=[]; lvl_prev=1+AI_BOOST*a0
    for i,y in enumerate(YEARS):
        a=adopt(y); lvl=1+AI_BOOST*a
        if i>0: ypot*= (1+G0)*(lvl/lvl_prev)
        lvl_prev=lvl
        sl=SL0-SL_DROP*(a-a0)/(1-a0)
        tok_rate=0.0 if scn=='A' else tau
        ubi=[0,0,0] if scn=='A' else (POP if scn=='B' else [1.0,0,0])
        intr=R*debt; wsh=[w/sum(W) for w in W]
        p=1-sl; tok=tok_rate*a*p; backfill=min(tok,TW*(SL0-sl)); dist=tok-backfill; corp=TC*(p-tok); atp=p-tok-corp; div=(1-RET)*atp; ret=RET*atp
        inv_k=inv*max(0.5,min(u_prev,1.05))
        dr=debt/(out[-1]['Y'] if out else 100.0)
        gs=max(GFLOOR,GSH-PHI*max(0,dr-1.0)); G=gs*ypot; OT=OLDTR*ypot
        # 자동 조절형 AI 배당: 수요가 잠재생산을 넘으면 배당을 줄이고 남는 토큰세는 재정에 귀속
        ck0=0;cd=0;cc=0
        for g in range(3):
            ck0+=MPC[g]*(sl*WAGE_SH[g]*(1-TW)+div*DIV_SH[g]*(1-TD)); cd+=MPC[g]*dist*ubi[g]
            cc+=MPC[g]*(intr*wsh[g]+OT*POP[g])+MPW[g]*W[g]
        lam=1.0
        if cd>0 and ADAPT:
            need=(1-ck0-inv_k-(cc+G)/ypot)/cd
            lam=max(0.0,min(1.0,need))
        distu=dist*lam
        yd_k=[];yd_c=[];ck=0
        for g in range(3):
            k=sl*WAGE_SH[g]*(1-TW)+div*DIV_SH[g]*(1-TD)+distu*ubi[g]
            c=intr*wsh[g]+OT*POP[g]
            yd_k.append(k); yd_c.append(c); ck+=MPC[g]*k
        yd=(cc+G)/(1-ck-inv_k)
        if _probe: return yd/ypot
        Y=min(yd,ypot); I=inv_k*Y
        C=[MPC[g]*(yd_k[g]*Y+yd_c[g])+MPW[g]*W[g] for g in range(3)]
        if sum(C)>Y-I-G: f=(Y-I-G)/sum(C); C=[c*f for c in C]
        YD=[yd_k[g]*Y+yd_c[g] for g in range(3)]; S=[YD[g]-C[g] for g in range(3)]
        W=[max(W[g]+S[g],0.01) for g in range(3)]
        rev=(TW*sl+TD*div+corp+tok)*Y; TR=distu*sum(ubi)*Y
        gbal=rev-(G+OT+TR+intr); debt-=gbal; fnl=ret*Y-I
        out.append(dict(year=y,a=a,sl=sl,ypot=ypot,Y=Y,u=Y/ypot,excess=max(0,yd-ypot),C=sum(C),Cg=C,I=I,G=G,OT=OT,TR=TR,gs=gs,
            YD=YD,S=S,W=W[:],rev=rev,rev_tok=tok*Y,backfill=backfill*Y,lam=lam,tok_pot=dist*Y,intr=intr,gbal=gbal,debt=debt,atp=atp*Y,fnl=fnl,hbal=sum(S)))
        u_prev=Y/ypot
    return out
def calib():
    lo,hi=0.0,0.6
    for _ in range(60):
        mid=(lo+hi)/2
        if run('A',inv=mid,_probe=True)>1: hi=mid
        else: lo=mid
    return (lo+hi)/2
INVC=calib()
if __name__=='__main__':
    print('INV',round(INVC,3))
    res={s:run(s) for s in 'ABC'}
    for s in 'ABC':
        for yr in (2027,2030,2035,2040,2050,2075,2126):
            r=res[s][yr-2027]
            print(s,yr,'Y%.0f pot%.0f u%.0f%% C/Y%.0f I/Y%.0f G/Y%.0f TR/Y%.1f debt/Y%.0f gbal%.1f hbal%.1f fnl%.1f low%.1f mid%.1f top%.1f'%(r['Y'],r['ypot'],r['u']*100,r['C']/r['Y']*100,r['I']/r['Y']*100,r['G']/r['Y']*100,r['TR']/r['Y']*100,r['debt']/r['Y']*100,r['gbal']/r['Y']*100,r['hbal']/r['Y']*100,r['fnl']/r['Y']*100,*r['YD']))
    json.dump(res,open('res.json','w'))
