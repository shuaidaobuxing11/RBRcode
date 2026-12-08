"""Download official annual files in resumable HTTP ranges and verify NASA's digest."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import subprocess
import time
import re

ROOT=Path(__file__).resolve().parent/"raw"
BLOCK=128*1024

def retrieve(job):
    url,start,end,dst=job
    if dst.exists() and dst.stat().st_size==end-start+1:
        return
    for attempt in range(5):
        temp=dst.with_suffix(".tmp")
        reply=subprocess.run(["curl","-LsSf","--connect-timeout","15","--max-time","150",
                              "--range",f"{start}-{end}","-w","%{http_code}","-o",str(temp),url],
                             capture_output=True,text=True)
        if reply.returncode==0 and reply.stdout=="206" and temp.stat().st_size==end-start+1:
            os.replace(temp,dst)
            return
        time.sleep(2*(attempt+1))
    raise RuntimeError(f"Range failed {url} {start}-{end}: {reply.stderr}")


def main():
    files=[]
    for sensor in ["viirs-snpp","viirs-jpss1"]:
        name=f"{sensor}_2025_United_States.csv";url=f"https://firms.modaps.eosdis.nasa.gov/data/country/{sensor}/2025/{name}"
        h=subprocess.check_output(["curl","-LsSfI","--retry","3","--max-time","35",url],text=True)
        length=int(re.findall(r"(?im)^content-length:\s*(\d+)",h)[-1])
        sha=re.findall(r"(?im)^x-amz-meta-sha256:\s*([0-9a-f]{64})",h)[-1]
        existing=ROOT/name
        if existing.exists() and existing.stat().st_size==length and hashlib.sha256(existing.read_bytes()).hexdigest()==sha:
            print(name,"already verified",sha,flush=True)
            continue
        folder=ROOT/(sensor+"_ranges");folder.mkdir(parents=True,exist_ok=True)
        jobs=[(url,start,min(length,start+BLOCK)-1,folder/f"{start:08d}.bin") for start in range(0,length,BLOCK)]
        files.append((name,sha,jobs))
    jobs=[t for _,_,l in files for t in l]
    with ThreadPoolExecutor(max_workers=24) as executor:
        for i,_ in enumerate(executor.map(retrieve,jobs),1):
            if i%40==0:
                print(i,len(jobs),flush=True)
    for name,sha,parts in files:
        temp=ROOT/(name+".assembled")
        with temp.open("wb") as out:
            for _,_,_,p in parts:
                out.write(p.read_bytes())
        assert hashlib.sha256(temp.read_bytes()).hexdigest()==sha, name
        os.replace(temp, ROOT/name)
        print(name,sha,flush=True)


if __name__=="__main__":
    main()
