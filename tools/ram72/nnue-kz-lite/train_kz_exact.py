"""KZ-Lite using exact G3 training schedule/control wrapper, full own holdout gate."""
import argparse,pathlib,sys,torch
import train_p0 as common
# Exact already tested isolated KZ feature implementation. Pin source before import.
KZ_SHA='a5aba07e7d2773da79d1bf5f442525f6b34450bde7c10338961ecca1cafe8f02'
def require(ok,message):
    if not ok: raise RuntimeError(message)
def init(net,model):
    expected=net.state_dict();actual=set(model);missing=set(expected)-actual
    if missing=={'kz'} and actual==set(expected)-{'kz'}:
        require(all(expected[k].shape==model[k].shape for k in actual),'shape')
        r=net.load_state_dict(model,strict=False)
        require(r.missing_keys==['kz'] and not r.unexpected_keys,'migration')
        require(torch.count_nonzero(net.kz).item()==0,'nonzero migration')
    else:
        require(actual==set(expected) and all(expected[k].shape==model[k].shape for k in actual),'inexact model')
        net.load_state_dict(model,strict=True)
def main():
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--base',required=True);parser.add_argument('--kz-source',required=True)
    parser.add_argument('--arm',choices=('kz','control'),required=True);parser.add_argument('--train-gate')
    o,args=parser.parse_known_args()
    A=common.load_base(pathlib.Path(o.base).resolve())
    src=pathlib.Path(o.kz_source).resolve()
    require(common.sha(src)==KZ_SHA,'KZ source hash mismatch')
    import importlib.util
    spec=importlib.util.spec_from_file_location('kz_exact_src',src);K=importlib.util.module_from_spec(spec);spec.loader.exec_module(K)
    A.p0_init=init
    flags=[i for i,x in enumerate(args) if x=='--export-only' or x.startswith('--export-only=')]
    if flags:
        require(len(flags)==1 and args[flags[0]]=='--export-only' and flags[0]+1<len(args) and bool(args[flags[0]+1]) and not args[flags[0]+1].startswith('-'),'invalid export-only')
    else:
        require(bool(o.train_gate),'training gate missing; quarantine never train')
        common.gate_validate(o.train_gate,args)
    if o.arm=='kz': A.Net,A.loss_of,A.export=K.Net,K.loss_of,K.export
    sys.argv=[sys.argv[0]]+args;A.main()
if __name__=='__main__':main()
