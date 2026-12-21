"""The host compares expected results. Submitted programs only see input and a read-only snapshot."""
import os
import subprocess
import time
import selectors
import tempfile
import uuid
from pathlib import Path

IMAGES={'python':'python:3.12-slim','node':'node:22-slim'}


def invoke(root, runtime, command, stdin):
    name='rf-'+uuid.uuid4().hex
    image=os.getenv('IMAGE_'+runtime.upper()) or IMAGES[runtime]
    args=['docker','run','--name',name,'--rm','--pull=never','--network=none',
          '--read-only','--cap-drop=ALL','--security-opt=no-new-privileges',
          '--user=65534:65534','--pids-limit=64','--memory=384m','--memory-swap=384m',
          '--cpus=1','--ulimit','nofile=128:128','--tmpfs','/tmp:rw,noexec,nosuid,size=32m',
          '--mount','type=bind,src='+str(root)+',dst=/src,readonly',
          '--log-driver=none','--workdir=/src','-i',image,*command]
    # No user-controlled Docker options. The process cannot inherit provider keys.
    env={k:v for k,v in os.environ.items() if k in ('HOME','PATH','DOCKER_HOST','DOCKER_CONTEXT','XDG_RUNTIME_DIR','DOCKER_CONFIG')}
    limit=65536
    buf=[bytearray(),bytearray()]
    proc=subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    try:
        with selectors.DefaultSelector() as sel:
            sel.register(proc.stdout,selectors.EVENT_READ,0)
            sel.register(proc.stderr,selectors.EVENT_READ,1)
            pending=memoryview(stdin.encode())
            if pending:
                sel.register(proc.stdin,selectors.EVENT_WRITE,2)
            else:
                proc.stdin.close()
            end=time.monotonic()+20
            while sel.get_map():
                if time.monotonic()>end:
                    return 'error','Execution exceeded 20 seconds.'
                for key,_ in sel.select(.2):
                    if key.data==2:
                        try:
                            pending=pending[os.write(key.fd,pending[:4096]):]
                        except BrokenPipeError:
                            pending=b''
                        if not pending:
                            sel.unregister(key.fd)
                            proc.stdin.close()
                        continue
                    chunk=os.read(key.fd,8192)
                    if not chunk:
                        sel.unregister(key.fd)
                    else:
                        buf[key.data].extend(chunk)
                        if len(buf[key.data])>limit:
                            return 'error','Output exceeded 64 KiB.'
        code=proc.wait(timeout=3)
        if code==125:
            return 'unavailable','Docker unavailable or image missing. Check docker info and pull the configured image.'
        out,err=[x.decode(errors='replace').strip() for x in buf]
        if code:
            return 'error',(err or out or f'Exit {code}')[-1500:]
        return 'ok',out
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
            subprocess.run(['docker','rm','-f',name],timeout=8,env=env,capture_output=True)
        for stream in (proc.stdin,proc.stdout,proc.stderr):
            stream.close()


def run(files, policy):
    kind=policy['runtime']
    if kind=='static' or os.getenv('RUN_DOCKER')!='1':
        return [],'Execution disabled or static profile selected.'
    if policy['entry'] not in files:
        return [],'The reviewer-defined entry point is absent.'
    results=[]
    try:
        with tempfile.TemporaryDirectory(prefix='reviewflow-') as temp:
            root=Path(temp).resolve()
            root.chmod(0o755)
            for name,content in files.items():
                path=root/name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(content)
                path.chmod(0o444)
                for parent in path.parents:
                    if parent==root:
                        break
                    parent.chmod(0o755)
            for i,case in enumerate(policy['checks'],1):
                command=['python','-B',policy['entry']] if kind=='python' else ['node',policy['entry']]
                state,output=invoke(root,kind,command,case['stdin'])
                if state=='unavailable':
                    return results, output
                passed=state=='ok' and output==case['expected'].strip()
                results.append({'id':i,'requirement':case['requirement'],'expected':case['expected'],
                                'actual':output[:4000],'passed':passed,'execution':state})
        return results,''
    except (OSError,subprocess.SubprocessError):
        return results,'Isolated runner unavailable. Check the local Docker engine, image and mount permissions.'
