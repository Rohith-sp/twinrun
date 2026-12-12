"""Execute untrusted programs only inside bounded, network-disabled Docker."""

import json
import subprocess
import uuid
from pathlib import Path

from twinrun.diff import compare_records


# The wrapper runs inside the container. No host interpreter executes generated code.
WRAPPER = r"""
import hashlib, json, os, pathlib, resource, shutil, subprocess, sys, threading
def run_job(src, dest, argv):
    root = pathlib.Path(dest)
    shutil.copytree(src, root, dirs_exist_ok=True)
    os.chdir(root)
    before = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).digest() for p in root.rglob('*') if p.is_file()}
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024*1024, 4*1024*1024))
    # GnuCOBOL statement trace streams through a FIFO and is aggregated to hit
    # counts, so trace volume never meets the file-size limit or the output cap.
    env, hits, trace_thread = dict(os.environ), {}, None
    if os.environ.get('TWINRUN_TRACE') == '1':
        fifo = '/work/.twinrun-trace'
        os.mkfifo(fifo)
        env.update(COB_SET_TRACE='Y', COB_TRACE_FILE=fifo)
        def collect():
            source = ''
            with open(fifo, 'r', errors='replace') as stream:
                for line in stream:
                    if line.startswith('Source:'):
                        source = os.path.basename(line.split("'")[1] if "'" in line else line[7:].strip())
                    elif 'Line:' in line:
                        key = source + ':' + line.rsplit('Line:', 1)[1].strip()
                        hits[key] = hits.get(key, 0) + 1
        trace_thread = threading.Thread(target=collect, daemon=True)
        trace_thread.start()
    with open('/work/.twinrun-stdout','wb') as out, open('/work/.twinrun-stderr','wb') as err:
        try:
            p = subprocess.Popen(argv, stdout=out, stderr=err, env=env, start_new_session=True)
            try:
                p.wait(timeout=25)
                status, code = ('ok' if p.returncode == 0 else 'crash'), p.returncode
            except subprocess.TimeoutExpired:
                status, code = 'timeout', None
            finally:
                # Kill the whole process group so grandchildren cannot outlive the job.
                try: os.killpg(p.pid, 9)
                except ProcessLookupError: pass
                p.wait()
        except OSError:
            status, code = 'crash', None
    trace = None
    if trace_thread is not None:
        try:
            # Wake a reader still waiting because the program never opened the trace.
            os.close(os.open(fifo, os.O_WRONLY | os.O_NONBLOCK))
        except OSError:
            pass
        trace_thread.join(5)
        trace = {'hits': dict(hits), 'complete': not trace_thread.is_alive()}
    coverage = {}
    if pathlib.Path('/work/.coverage').exists():
        subprocess.run(['python','-m','coverage','json','--data-file=/work/.coverage','-o','/work/.coverage.json'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if pathlib.Path('/work/.coverage.json').exists():
            coverage = json.loads(pathlib.Path('/work/.coverage.json').read_text())
    files = {}
    if any(pathlib.Path(name).stat().st_size > 1048576 for name in ('/work/.twinrun-stdout','/work/.twinrun-stderr')):
        status = 'output_limit'
    for p in root.rglob('*'):
        name = str(p.relative_to(root))
        if p.is_file() and not p.is_symlink():
            if name in before and hashlib.sha256(p.read_bytes()).digest() == before[name]:
                continue
            if p.stat().st_size <= 1024*1024:
                files[name] = p.read_bytes().decode('latin1')
            else:
                status = 'output_limit'
    deleted = sorted(name for name in before if not (root / name).exists())
    return {'status':status,'exit_code':code,'deleted_files':deleted,'stdout':pathlib.Path('/work/.twinrun-stdout').read_bytes()[:1048576].decode('latin1'),
            'stderr':pathlib.Path('/work/.twinrun-stderr').read_bytes()[:1048576].decode('latin1'),'files':files,'coverage':coverage,'trace':trace}

if sys.argv[1] == '--batch':
    jobs = json.loads(pathlib.Path('/src/jobs.json').read_text())
    results = []
    for n, job in enumerate(jobs):
        results.append(run_job('/src/' + job['dir'], f'/work/job{n}', job['argv']))
        shutil.rmtree(f'/work/job{n}', ignore_errors=True)
    print(json.dumps(results))
else:
    print(json.dumps(run_job('/src', '/work/job', sys.argv[1:])))
"""


class Sandbox:
    def __init__(self, image="twinrun-runtime:local", timeout=30):
        self.image, self.timeout = image, timeout

    def command(self, directory: Path, args: list[str], name: str, trace: bool = False) -> list[str]:
        return [
            "docker", "run", "--rm", "--name", name, "--network=none",
            *(["-e", "TWINRUN_TRACE=1"] if trace else []),
            "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--memory=256m", "--memory-swap=256m", "--cpus=1", "--pids-limit=64", "--ulimit", "nofile=256",
            "--user=65534:65534", "--tmpfs", "/work:rw,exec,size=32m,mode=1777",
            "--tmpfs", "/tmp:rw,noexec,size=16m,mode=1777",
            # ":z" relabels the staging dir for SELinux hosts (Fedora/RHEL); a no-op elsewhere.
            "-v", f"{directory.resolve()}:/src:ro,z",
            self.image, "python", "-c", WRAPPER, *args,
        ]

    def run(self, directory: Path, args: list[str], *, trace: bool = False) -> dict:
        """Run args in the sandbox; trace=True collects GnuCOBOL statement hits."""
        return self._invoke(directory, args, self.timeout, 1, trace)[0]

    def run_many(self, directory: Path, jobs: list[dict]) -> list[dict]:
        """Run each job (a subdirectory plus argv) in one container, each in a fresh copy."""
        (directory / "jobs.json").write_text(json.dumps(jobs))
        return self._invoke(directory, ["--batch"], self.timeout + 30 * len(jobs), len(jobs))

    def _invoke(self, directory: Path, args: list[str], timeout: float, count: int, trace: bool = False) -> list[dict]:
        name = "twinrun-" + uuid.uuid4().hex
        failure = lambda **kw: [{"exit_code": None, "stdout": "", "files": {}, **kw} for _ in range(count)]
        try:
            process = subprocess.run(self.command(directory, args, name, trace),
                                     capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=10)
            return failure(status="timeout", stderr="timeout")
        except FileNotFoundError as exc:
            raise RuntimeError("Docker is required to execute programs safely") from exc
        if process.returncode != 0:
            detail = process.stderr.decode(errors="replace")[-4000:]
            if "No space left" in detail:
                detail = "Sandbox scratch space (32 MB /work) exhausted: program, inputs and outputs are too large.\n" + detail
            return failure(status="environment_error", exit_code=process.returncode, stderr=detail)
        try:
            result = json.loads(process.stdout)
            return result if isinstance(result, list) else [result]
        except (ValueError, UnicodeDecodeError):
            return failure(status="environment_error", stderr="Invalid sandbox result")


def compare_execution(oracle: dict, python: dict) -> dict:
    outputs = {"stdout": compare_records(oracle["stdout"].encode("latin1"), python["stdout"].encode("latin1"))}
    for name in sorted(set(oracle["files"]) | set(python["files"])):
        left, right = oracle["files"].get(name), python["files"].get(name)
        outputs[name] = compare_records((left or "").encode("latin1"), (right or "").encode("latin1"))
        if (left is None) != (right is None):
            outputs[name]["missing"] = "oracle" if left is None else "python"
    parity = (oracle["status"] == python["status"] == "ok"
              and oracle["exit_code"] == python["exit_code"] == 0
              and oracle["stdout"] == python["stdout"] and oracle["files"] == python["files"]
              and oracle.get("deleted_files", []) == python.get("deleted_files", [])
              and all(not item["differences"] and not item.get("missing") for item in outputs.values()))
    return {"parity": parity, "outputs": outputs,
            "matched": sum(item["matched"] for item in outputs.values()),
            "total": sum(item["total"] for item in outputs.values()),
            "oracle_status": oracle["status"], "python_status": python["status"]}
