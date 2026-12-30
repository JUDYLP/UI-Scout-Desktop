"""Inference only. Neither document answers nor page indices are read here."""
import sys,torch
from v21.model import infer
from .common import *
from .reader import measure
from .net import setup
from .office import run_office

def run(split):
    require(split in ('dev','blind'),'split')
    if split=='blind':
        from .lock import verify
        verify()
    dest=D/('first' if split=='blind' else ('trial_numeric' if read(D/'selection.json').get('review')=='numeric' else 'trial'))
    require(not (dest/'seal.json').exists(),'predictions already sealed')
    dest.mkdir(exist_ok=split=='blind')
    model=setup(O/'adapter');net=model[1]
    net.load_adapter(str(PARENT),adapter_name='baseline22',is_trainable=False)
    for arm,name in [('v23','reader23'),('v22','baseline22')]:
        net.set_adapter(name);net.eval()
        if split=='blind':
            measure(model,split,dest/(arm+'.json'),True)
            torch.cuda.empty_cache()
            old=ROOT/'training/v21'
            prior=dest/(arm+'-regression.json')
            guesses=read(prior) if prior.exists() else infer(model,old/'blind/ready',read(old/'questions.json'))
            save(dest/(arm+'-regression.json'),guesses)
            print(arm,'regression',len(guesses),flush=True)
        torch.cuda.empty_cache()
        run_office(model,arm,split,dest)
    save(dest/'seal.json',{p.name:sha(p) for p in dest.iterdir() if p.is_file()})
    print('sealed',now())
if __name__=='__main__':run(sys.argv[1])
