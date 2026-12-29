"""Ask the installed Codex app-server to discover the exact packaged skill in isolation."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import threading
import queue
import zipfile

ROOT=Path(__file__).resolve().parents[1]
def main():
    cmd=shutil.which('codex')
    if not cmd: raise SystemExit('Codex CLI is not installed; discovery not verified')
    with tempfile.TemporaryDirectory(prefix='blake-codex-discovery-') as td:
        d=Path(td)
        project=d/'project';project.mkdir()
        (project/'.agents'/'skills').mkdir(parents=True)
        with zipfile.ZipFile(ROOT/'blake-ui-motion.zip') as z:
            z.extractall(project/'.agents'/'skills')
        subprocess.run(['git','init','-q',str(project)],check=True)
        home=d/'codex-home';home.mkdir()
        env=os.environ.copy();env['CODEX_HOME']=str(home)
        proc=subprocess.Popen([cmd,'app-server','--listen','stdio://'],cwd=project,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8')
        responses=queue.Queue()
        def pump():
            for line in proc.stdout:
                try: responses.put(json.loads(line))
                except ValueError: pass
        threading.Thread(target=pump,daemon=True).start()
        def send(msg):
            proc.stdin.write(json.dumps({'jsonrpc':'2.0',**msg})+'\n');proc.stdin.flush()
        def get(n):
            end=time.monotonic()+30
            while time.monotonic()<end:
                msg=responses.get(timeout=max(.01,end-time.monotonic()))
                if msg.get('id')==n:
                    if 'error' in msg: raise RuntimeError(msg['error'])
                    return msg['result']
            raise TimeoutError(n)
        try:
            send({'id':1,'method':'initialize','params':{'clientInfo':{'name':'blake-skill-qa','version':'1.0.0'}}}); get(1)
            send({'method':'initialized'})
            send({'id':2,'method':'skills/list','params':{'cwds':[str(project)],'forceReload':True}})
            result=get(2)['data']
            expected=(project/'.agents'/'skills'/'blake-ui-motion'/'SKILL.md').resolve()
            matches=[s for cwd in result for s in cwd['skills'] if s['name']=='blake-ui-motion']
            local=[s for s in matches if Path(s['path']).resolve()==expected]
            errors=[e for cwd in result for e in cwd.get('errors',[]) if 'blake-ui-motion' in e['path']]
            assert len(local)==1 and local[0]['enabled'] and not errors, (local,errors)
            print('PASS Codex app-server discovered exact installed project copy; enabled=true; no skill errors')
            print('Version:',(expected.parent/'VERSION').read_text().strip())
            print('No inference was requested; actual model execution is a separate check.')
        finally:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired: proc.kill();proc.wait()
if __name__=='__main__': main()
