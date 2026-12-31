"""Read Android BTSnoop H4 capture, yielding only established RFCOMM data rows."""
import struct

def rfcomm_rows(path):
    with open(path,"rb") as src:
        if src.read(16)!=b"btsnoop\x00"+struct.pack(">II",1,1002):
            raise ValueError("expected BTSnoop v1 HCI UART H4")
        fragments={}; pending={}; routes={}; generation={}; first=None; index=0
        def forget(handle):
            for mapping in (fragments,pending,routes):
                for k in list(mapping):
                    if k[0]==handle: del mapping[k]
            generation[handle]=generation.get(handle,0)+1
        while True:
            hdr=src.read(24)
            if not hdr:break
            if len(hdr)!=24:raise ValueError("truncated BTSnoop header")
            original,n,flags,drops,ts=struct.unpack(">IIIIQ",hdr)
            if n>16*1024*1024:raise ValueError("invalid record length")
            packet=src.read(n);index+=1
            if len(packet)!=n:raise ValueError("truncated BTSnoop record")
            if first is None:first=ts
            if len(packet)>=7 and packet[:2]==b"\x04\x05" and packet[3]==0:
                forget(int.from_bytes(packet[4:6],"little")&0xfff)
            if len(packet)<5 or packet[0]!=2:continue
            hf,size=struct.unpack_from("<HH",packet,1)
            h=hf&4095;pb=(hf>>12)&3;di=flags&1;key=(h,di)
            if len(packet)!=size+5:
                fragments.pop(key,None);continue
            part=packet[5:]
            if pb!=1:
                fragments.pop(key,None)
                if len(part)<4:continue
                length,cid=struct.unpack_from("<HH",part)
                fragments[key]=(length,cid,bytearray(part[4:]))
            elif key in fragments:
                fragments[key][2].extend(part)
            if key not in fragments:continue
            length,cid,b=fragments[key]
            if len(b)<length:continue
            del fragments[key]
            if len(b)!=length:continue
            if cid==1:
                pos=0
                while pos+4<=len(b):
                    code,ident,k=struct.unpack_from("<BBH",b,pos)
                    if pos+4+k>len(b):break
                    body=b[pos+4:pos+4+k];pos+=4+k
                    if code==2 and k==4:
                        psm,scid=struct.unpack("<HH",body)
                        if psm==3:pending[(h,di,ident)]=scid
                    elif code==3 and k==8:
                        dcid,scid,result,status=struct.unpack("<HHHH",body)
                        req=(h,1-di,ident)
                        if result==0 and pending.get(req)==scid:
                            routes[(h,1-di,dcid)]=True
                            routes[(h,di,scid)]=True
                            pending.pop(req,None)
                        elif result!=1:pending.pop(req,None)
                    elif code in (6,7) and k==4:
                        dcid,scid=struct.unpack("<HH",body)
                        if code==6:
                            routes.pop((h,di,dcid),None)
                            routes.pop((h,1-di,scid),None)
                        else:
                            routes.pop((h,1-di,dcid),None)
                            routes.pop((h,di,scid),None)
                continue
            if not routes.get((h,di,cid)):continue
            if len(b)<4 or b[1] not in (0xef,0xff):continue
            dlci=b[0]>>2
            if dlci==0:continue
            count=b[2]>>1;off=3
            if not b[2]&1:
                if len(b)<5:continue
                count|=b[3]<<7;off=4
            if len(b)==off+count+2 and b[1]==0xff:off+=1
            if len(b)!=off+count+1 or count==0:continue
            data=b[off:off+count]
            channel=f"{h}-{generation.get(h,0)}-{dlci}"
            yield f"{index}\t{(ts-first)/1e6:.6f}\t{di}\t{channel}\t{data.hex()}\n"
