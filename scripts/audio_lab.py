#!/usr/bin/env python3
"""QuickBuds offline read-only audio protocol inspection. Python 3, no dependencies."""
import argparse
import cmath
import json
import math
import re
import struct
from pathlib import Path

FREQUENCIES = [80, 250, 1200, 2400, 4800, 10000]
EXPECTED_EQ = [62, 250, 1000, 4000, 8000, 16000]  # verified Air7 Pro capture
NAMES = {0x8115: "golden_record", 0x8116: "golden_hearing_filters",
         0x811e: "golden_scan_record", 0x811f: "golden_scan_filters",
         0x810f: "eq_selected", 0x8122: "eq_presets", 0x0506: "eq_presets_push",
         0x812c: "dynamic_bands", 0x0508: "dynamic_band_push",
         0x8124: "dynamic_single", 0x812a: "spatial_type", 0x0510: "spatial_type_push",
         0x810d: "feature_status", 0x0503: "feature_push", 0x0116: "hearing_filter_query",
         0x011f: "scan_filter_query", 0x041b: "dynamic_setting", 0x0418: "eq_setting",
         0x0403: "feature_setting", 0x041e: "spatial_source_setting",
         0x0415: "golden_scan_write", 0x0204: "device_push"}
def u16(b): return int.from_bytes(b, "little")
def signed(b): return b if b < 128 else b - 256
def need(test):
    if not test: raise ValueError("unexpected payload format")
def response(coeff, fs, hz):
    if fs <= 0 or hz >= fs / 2: return None
    z = cmath.exp(-2j * math.pi * hz / fs)
    gain = 0.0
    for a0, a1, a2, b0, b1, b2 in zip(*[iter(coeff)]*6):
        a, b = abs(a0+a1*z+a2*z*z), abs(b0+b1*z+b2*z*z)
        if a <= 0 or b <= 0: return None
        gain += 20 * math.log10(b/a)
    return round(gain, 6) if math.isfinite(gain) else None

def peaking_fit(c, fs):
    """Infer RBJ peaking parameters only when a forward reconstruction agrees."""
    if len(c)!=6 or fs<=0 or c[0]==0: return None
    if c[:3] == c[3:]: return {"type":"identity","gain_db":0.0}
    a0,a1,a2,b0,b1,b2=(x/c[0] for x in c)
    try:
        cosine=-a1/(1+a2)
        if not -1<cosine<1 or not 0<1-a2: return None
        w=math.acos(cosine)
        A=math.sqrt((b0-b2)/(1-a2))
        alpha=A*(1-a2)/(1+a2)
        Q=math.sin(w)/(2*alpha)
        if not (A>0 and Q>0 and math.isfinite(Q)): return None
        norm=1+alpha/A
        predicted=[1, -2*cosine/norm, (1-alpha/A)/norm,
                   (1+alpha*A)/norm, -2*cosine/norm, (1-alpha*A)/norm]
        actual=[a0,a1,a2,b0,b1,b2]
        err=max(abs(x-y) for x,y in zip(actual,predicted))
        if err>1e-6: return None
        return {"type":"peaking (RBJ fit)","center_hz":round(w*fs/(2*math.pi),4),
                "gain_db":round(40*math.log10(A),5),"q":round(Q,6),
                "normalized_coefficient_max_error":err}
    except (ValueError,ZeroDivisionError,OverflowError): return None

def scan_parameters(data):
    """Air7 Pro (064C12): 12 little-endian <Ifff> records, 6 per ear.
    Field order validated against matching per-ear filter replies. Never infer missing bytes.
    """
    need(len(data)==192)
    ears={}
    for side,name in enumerate(("left","right")):
        stages=[]
        for j in range(6):
            kind,gain,hz,q=struct.unpack_from("<Ifff",data,side*96+j*16)
            need(kind==1 and all(math.isfinite(x) for x in (gain,hz,q)))
            if (gain,hz,q)==(0.0,0.0,0.0):
                stages.append({"type":"identity_slot","gain_db":0.0})
            else:
                need(0<hz<22050 and q>0)
                stages.append({"type":"peaking","gain_db":gain,"center_hz":hz,"q":q})
        ears[name]=stages
    return ears

def scan_record(p, profile):
    need(len(p)>=3)
    declared=u16(p[1:3])
    if len(p)!=7+declared:
        return {"layout":"unverified; no UID or scan coefficients inferred","declared_length":declared,"bytes_after_header":len(p)-3}
    result={"profile":profile(p[-4:]),"scan_data_length":declared}
    if declared==192 and p[0] in (1,3):
        result["scan_parameters"]=scan_parameters(p[3:-4])
    return result

def decode(cmd, p, profile):
    if cmd not in NAMES: return {}
    if cmd & 0x8000:
        need(p)
        if p[0] != 0: return {"status": p[0], "available": False}
        p = p[1:]
    if cmd == 0x8115:
        need(len(p)>=42 and p[:2]==b"\x03\x0c")
        values = {}
        for i in range(2, 38, 3):
            side, freq, val = p[i:i+3]
            need(side in (1,2) and 1<=freq<=6 and (side,freq) not in values)
            values[side,freq] = signed(val)
        return {"profile":profile(p[38:42]), "test_values_unit":"protocol units, not acoustic dB SPL",
                "ears":{name:{str(f):values[side,i+1] for i,f in enumerate(FREQUENCIES)}
                        for side,name in [(1,"left"),(2,"right")]}}
    if cmd == 0x811e:
        return scan_record(p,profile)
    if cmd == 0x0415:
        if len(p)==199 and p[0] in (1,3):
            return scan_record(p,profile)
        return {"observed":True}
    if cmd == 0x0204:
        if len(p)==200 and p[:2]==b"\x0e\x03":
            return scan_record(p[1:],profile)
        return {"observed":True}
    if cmd == 0x011f:
        if len(p)==198 and u16(p[:2])==192:
            return {"profile":profile(p[-4:]),"scan_parameters":scan_parameters(p[2:-4])}
        return {"observed":True}
    if cmd in (0x8116,0x811f):
        scan=cmd==0x811f
        start=10 if scan else 9
        need(len(p)>=start)
        side=p[4]
        fs=u16(p[5:7]) if scan else 44100
        n=u16(p[7:9] if scan else p[5:7])
        need(fs>0 and n>0 and len(p)==start+4*n)
        if scan and side in (1,2):
            # A verified Air7 Pro response carries just one ear, with a matching packet id.
            need(n==36 and p[9]==side)
        else:
            need(side==4 and n%12==0)
        coeff=struct.unpack("<"+"f"*n,p[start:])
        need(all(math.isfinite(c) for c in coeff))
        ears={}
        grid=sorted(set(FREQUENCIES+EXPECTED_EQ+[round(20*1000**(i/120)) for i in range(121)]))
        groups=[("left" if side==1 else "right",coeff)] if scan and side in (1,2) else [("left",coeff[:n//2]),("right",coeff[n//2:])]
        for name,c in groups:
            ears[name]={"biquad_order":"a0,a1,a2,b0,b1,b2","coefficients":list(c),"stage_fits":[peaking_fit(c[i:i+6],fs) for i in range(0,len(c),6)],
                        "calculated_db":{str(f):response(c,fs,f) for f in grid}}
        return {"profile":profile(p[:4]),"sample_rate_hz":fs,"ears":ears,
                "enhance_type":None if scan else p[8],
                "interpretation":"calculated filter response, not measured earbud output"}
    if cmd in (0x8122,0x0506):
        need(p)
        n,p=p[0],p[1:]; presets=[]
        for _ in range(n):
            need(len(p)>=6)
            selected,lo,hi,idx,k=p[:5]
            need(len(p)>=6+k)
            bands=p[5+k]; end=6+k+3*bands
            need(len(p)>=end)
            b=[{"hz":u16(p[i:i+2]),"gain_db":signed(p[i+2])}
               for i in range(6+k,end,3)]
            presets.append({"id":idx,"selected":bool(selected),"min":signed(lo),"max":signed(hi),
                            "bands":b,"matches_verified_air7pro_layout":[x["hz"] for x in b]==EXPECTED_EQ})
            p=p[end:]
        need(not p)
        return {"presets":presets}
    if cmd in (0x812c,0x0508,0x041b):
        if cmd==0x812c:
            need(p and len(p)==1+4*p[0]); p=p[1:]
        else: need(len(p)==4)
        return {"bands":[{"band":p[i+3],"min":signed(p[i]),"max":signed(p[i+1]),
                           "level":signed(p[i+2]),"unit":"protocol level, not verified dB"}
                          for i in range(0,len(p),4)]}
    if cmd in (0x810d,0x0503):
        need(p and len(p)==1+2*p[0])
        return {"audio_feature_values":{f"0x{p[i]:02X}":p[i+1] for i in range(1,len(p),2)
                                         if p[i] in (0x0b,0x18,0x1b,0x1d)}}
    if cmd in (0x810f,0x812a,0x0510,0x041e):
        need(len(p)==1); return {"value":p[0]}
    if cmd==0x0403:
        need(len(p)==2); return {"feature":f"0x{p[0]:02X}","value":p[1]} if p[0] in (0x0b,0x18,0x1b,0x1d) else {}
    if cmd==0x8124:
        need(len(p)>=3); return {"level":signed(p[2]),"unit":"protocol level"}
    return {"observed":True}  # no raw payload or names exported

class Stream:
    def __init__(self):
        self.buf=bytearray(); self.parts=None; self.next_slice=0
    def feed(self, data):
        self.buf.extend(data)
        while self.buf:
            if self.buf[0]!=0xaa:
                self.buf.pop(0); continue
            length=0; end=None
            for i in range(1,min(4,len(self.buf))):
                b=self.buf[i]; length|=(b&127)<<(7*(i-1))
                if not b&128: end=i+1; break
            if end is None:
                if len(self.buf)<4: break
                self.buf.pop(0); continue
            if length<3 or length>4096:
                self.buf.pop(0); continue
            if len(self.buf)<end+length: break
            body=bytes(self.buf[end:end+length]); del self.buf[:end+length]
            sl=body[0]
            if body[1]!=0 or sl not in (0,1,2,3):
                self.parts=None; continue
            if sl==0:
                self.parts=None; msg=body[2:]
            else:
                if sl==1:
                    self.parts=bytearray() if body[2]==0 else None
                    self.next_slice=0
                if self.parts is None or body[2]!=self.next_slice:
                    self.parts=None; continue
                self.parts.extend(body[3:]); self.next_slice+=1
                if len(self.parts)>65540: self.parts=None; continue
                if sl!=3: continue
                msg=bytes(self.parts); self.parts=None
            if len(msg)>=5 and u16(msg[3:5])==len(msg)-5:
                yield u16(msg[:2]),msg[2],msg[5:]

def inspect(lines, tsv=False):
    streams={}; events=[]; profiles={}; invalid=0
    def profile(raw):
        if raw not in profiles: profiles[raw]=f"profile_{len(profiles)+1}"
        return profiles[raw]
    for line_no,line in enumerate(lines,1):
        if tsv:
            parts=line.rstrip("\n").split("\t")
            if len(parts)!=5: continue
            frame,relative,direction,channel,raw=parts
            raw=raw.replace(":","")
            if not re.fullmatch(r"[0-9a-fA-F]+",raw): continue
            key=(direction,channel); label=f"frame {frame} / {relative}s"
        else:
            m=re.search(r"\b(TX|RX):\s*((?:[0-9a-fA-F]{2}(?:\s+|$))+|[0-9a-fA-F]+)",line)
            if not m: continue
            direction,raw=m.groups(); key=(direction,"log"); label=f"line {line_no}"
        try: data=bytes.fromhex(raw)
        except ValueError: invalid+=1; continue
        for cmd,seq,p in streams.setdefault(key,Stream()).feed(data):
            event={"source":label,"direction":direction,"command":f"0x{cmd:04X}","sequence":seq,"length":len(p)}
            if cmd in NAMES:
                event["kind"]=NAMES[cmd]
                try: event.update(decode(cmd,p,profile))
                except (ValueError,IndexError,struct.error): event["decode_error"]="unsupported or incomplete layout"; invalid+=1
            events.append(event)
    return {"schema":1,"events":events,"decode_errors":invalid,
            "unparsed_buffer_bytes":sum(len(v.buf) for v in streams.values()),
            "limitations":["No Bluetooth connection or transmission", "Only documented layouts decoded",
                           "Unknown commands retain IDs and lengths only", "No acoustic measurement",
                           "Do not assume absent packets mean unsupported features"]}

def selftest():
    def frame(cmd,p):
        body=b"\0\0"+cmd.to_bytes(2,"little")+b"\x01"+len(p).to_bytes(2,"little")+p
        n=len(body); prefix=bytes([n]) if n<128 else bytes([n%128+128,n//128])
        return b"\xaa"+prefix+body
    f=frame(0x8116,b"\0"+b"\1\2\3\4\4"+b"\x24\0\0\1"+struct.pack("<36f",*([1,0,0,2,0,0]*6)))
    result=inspect(["RX: "+f.hex(" ")+" "])
    assert result["events"][0]["ears"]["left"]["calculated_db"]["80"]==18.0618
    g=frame(0x812c,bytes([0,3,251,5,4,1,251,5,2,2,251,5,254,3]))
    assert inspect(["RX: "+g.hex(" ")+" "])["events"][0]["bands"][2]["level"]==-2
    st=Stream(); assert not list(st.feed(f[:10])); assert list(st.feed(f[10:]))[0][0]==0x8116
    eq=frame(0x8122, bytes([0,1,1,250,6,4,0,1])+struct.pack("<Hb",5000,-3))
    assert inspect(["RX: "+eq.hex(" ")+" "])["events"][0]["presets"][0]["bands"]==[{"hz":5000,"gain_db":-3}]
    failed=frame(0x8116,b"\x01")
    assert inspect(["RX: "+failed.hex(" ")+" "])["events"][0]["available"] is False
    message=bytes.fromhex("2c81010e00")+g[-14:]
    def sl(kind,seq,data):
        b=bytes([kind,0,seq])+data
        return bytes([0xaa,len(b)])+b
    st=Stream()
    assert not list(st.feed(sl(1,0,message[:6])))
    assert list(st.feed(sl(3,1,message[6:])))[0][0]==0x812c
    uid=bytes([1,2,3,4])
    raw=struct.pack("<Ifff",1,1.5,1000.0,2.0)*11+struct.pack("<Ifff",1,0,0,0)
    assert decode(0x011f,b"\xc0\x00"+raw+uid,lambda _:"test")["scan_parameters"]["right"][-1]["type"]=="identity_slot"
    assert decode(0x0415,b"\x03\xc0\x00"+raw+uid,lambda _:"test")["scan_parameters"]["left"][0]["center_hz"]==1000.0
    assert "scan_parameters" not in decode(0x811e,b"\0\x03\xc0\x00"+raw[:-1],lambda _:"test")
    for side,name in [(1,"left"),(2,"right")]:
        p=b"\0"+uid+bytes([side])+struct.pack("<HH",44100,36)+bytes([side])+struct.pack("<36f",*([1,0,0,1,0,0]*6))
        result=decode(0x811f,p,lambda _:"test")
        assert list(result["ears"])==[name]
        assert result["ears"][name]["calculated_db"]["1000"]==0.0
    print("Self-test passed (synthetic frames only).")

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input",nargs="?",type=Path)
    mode=ap.add_mutually_exclusive_group()
    mode.add_argument("--tsv",action="store_true"); mode.add_argument("--hci",action="store_true")
    ap.add_argument("-o","--output",type=Path); ap.add_argument("--self-test",action="store_true")
    a=ap.parse_args()
    if a.self_test: selftest()
    else:
        if not a.input or not a.output: ap.error("input and --output required")
        if a.input.resolve()==a.output.resolve(): ap.error("input must differ from output")
        if a.hci:
            from hci_input import rfcomm_rows
            result=inspect(rfcomm_rows(a.input),True)
        else:
            with a.input.open(errors="replace") as f: result=inspect(f,a.tsv)
        if not result["events"]: ap.error("no valid packets found; no report written")
        with a.output.open("x") as f: json.dump(result,f,indent=2,allow_nan=False)
        print(f"{len(result['events'])} frames; {a.output}")
