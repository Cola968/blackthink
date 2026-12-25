"""Prospective pre-registered one-variable paired teacher differential target, synthetic-only tested.
No actual training or data release; do not attach to trainer without new independent gate/lease.
"""
import numpy as np
SCALE=400.0;EPS=1e-6

def sigmoid_cp(x):
 return 1/(1+np.exp(-np.clip(np.asarray(x,dtype=np.float64),-10000,10000)/SCALE))
def differential_target(base_integer_cp,exact20_raw_cp,exact40_raw_cp):
 """Use same clipped-label sigmoid convention, but retain initial exact Gen13 static probability."""
 base,c20,c40=map(lambda x:np.asarray(x,dtype=np.float64),(base_integer_cp,exact20_raw_cp,exact40_raw_cp))
 if base.shape!=c20.shape or base.shape!=c40.shape or not(np.isfinite(base).all()and np.isfinite(c20).all()and np.isfinite(c40).all()):raise ValueError('unmatched/nonfinite target')
 if np.any(np.abs(c20)>=31872)or np.any(np.abs(c40)>=31872):raise ValueError('mate-like target excluded')
 basep=sigmoid_cp(base);p=basep+sigmoid_cp(np.clip(c40,-1000,1000))-sigmoid_cp(np.clip(c20,-1000,1000))
 return np.clip(p,EPS,1-EPS)
def implied_cp(p):
 p=np.asarray(p,dtype=np.float64)
 if not(np.isfinite(p).all()and np.all(p>=EPS)and np.all(p<=1-EPS)):raise ValueError('invalid probability')
 return SCALE*np.log(p/(1-p))
if __name__=='__main__':
 import json
 C=[]
 def ck(k,a):assert a,k;C.append(k)
 base=np.array([-100,0,100],float);a=np.array([40,20,-40]);b=np.array([50,20,-60]);p=differential_target(base,a,b);ck('identical labels preserve exact clamped baseline',np.allclose(differential_target(base,a,a),sigmoid_cp(base),rtol=0,atol=2e-16));ck('delta direction retained',p[0]>sigmoid_cp(base)[0]and p[1]==sigmoid_cp(base)[1]and p[2]<sigmoid_cp(base)[2]);ck('source clipping same ±1000',np.allclose(differential_target(base,[2000,0,-2000],[3000,0,-3000]),sigmoid_cp(base)));ck('extreme correction bounded',EPS<=float(differential_target([9000],[-1000],[1000])[0])<=1-EPS);ck('inverse probability finite',np.isfinite(implied_cp(p)).all());
 for name,a,b,c in [('mate',[0],[31872],[0]),('nonfinite',[float('nan')],[0],[0]),('shape mismatch',[0,0],[0],[0])]:
  try:differential_target(a,b,c)
  except ValueError:C.append(name+' rejected')
  else:raise AssertionError(name)
 print(json.dumps({'scope':'synthetic only differential algebra; no project train/model/labels','passed':len(C),'checks':C},indent=2))
