from experiment import *
def pair(s):
    t=time.monotonic()
    while not (BASE/'formal'/str(s)/'K1/D4/done.json').is_file():
        require(time.monotonic()-t<1800,('missing source',s));time.sleep(4)
    run((s,'K1','R0',20480,'formal','base'))
    run((s,'K1','R1',-1,'formal','base'))
    return s
if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=2)as pool:
        for s in pool.map(pair,CFG['seeds']):print('refined',s,flush=True)

