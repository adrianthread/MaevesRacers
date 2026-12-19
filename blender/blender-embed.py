import json,base64,sys,os
src,dst=sys.argv[1],sys.argv[2]
j=json.load(open(src))
for b in j['buffers']:
    data=open(os.path.join(os.path.dirname(src),b['uri']),'rb').read()
    b['uri']='data:application/octet-stream;base64,'+base64.b64encode(data).decode()
json.dump(j,open(dst,'w'),separators=(',',':'))
