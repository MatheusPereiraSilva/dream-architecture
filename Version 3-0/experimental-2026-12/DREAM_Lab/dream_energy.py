#!/usr/bin/env python3
"""Frozen DREAM-A v0.2 energy experiment. Copy to DREAM_Lab root.
No downloads, no root, no changes to old source or reserved holdout.
"""
import argparse, ctypes as C, hashlib, json, math, os, platform, random, re
import statistics as S, subprocess, sys, threading, time, traceback, zipfile
from pathlib import Path
from datetime import datetime, timezone

LAB = Path(__file__).resolve().parent
EXP = LAB / "experiments/authority_v02"
GOV = LAB / "experiments/governance"
ARMS = ("DREAM", "DREAM-A", "RAG-no-gate", "RAG-A", "SAFE-Mem")
REPEATS, INTERVAL, IDLE, WARM = 3, 0.2, 20, 6
MODEL_SHA = "da5c9930891bea8fef464ab3827008e1c461000d9911be8da474e0c6772f4689"
PROTOCOL = """Energy benchmark v1, historical Governance300 only, not holdout.
Three technical repeats of 300 identical cases per arm (4500 measured executions).
Seeded arm order, independent fresh chat/embedding servers per arm block.
Six identical historical warm-up queries per arm excluded from measurement.
20 s loaded-server idle baseline immediately before measured block.
Measure whole GPU-board power (NVML, nominal 5 Hz), trapezoidal integration;
prefer NVML board energy-counter delta when a working counter is available
in preflight. The method is fixed before all blocks. CPU package energy
optional via readable top-level powercap package domains, sampled with wrap
handling; not total system power. GPU and CPU reported separately.
Report gross and signed idle-subtracted energy, elapsed time, average and
sampled peak power, gross J/attempt and J/exact answer, exact-match and
governance metrics, coverage, temperature, and all individual repeats.
Measurement includes inference, retrieval, embedding, and logging within
each block, excludes process startup, weights loading, warm-up and baseline.
CPU and GPU telemetry include other host activity. Keep machine quiet,
same power settings and model versions; no game/browser/background jobs.
No changes to frozen algorithms, labels, prompts, thresholds or metrics.
No statistical population inference from three technical repeats.
Historical synthetic corpus, no independent accuracy claim. No early
stopping by result; errors/partial runs retained and excluded from a
complete energy comparison. No new holdout tuning or execution.
"""

def dump(p, obj):
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

class NVML:
    def __init__(self, idx):
        self.lib = C.CDLL("libnvidia-ml.so.1")
        self.handle = C.c_void_p()
        self.check(self.lib.nvmlInit_v2())
        self.check(self.lib.nvmlDeviceGetHandleByIndex_v2(C.c_uint(idx), C.byref(self.handle)))
        name = C.create_string_buffer(128)
        self.check(self.lib.nvmlDeviceGetName(self.handle, name, C.c_uint(len(name))))
        self.name = name.value.decode()
    @staticmethod
    def check(rc):
        if rc != 0:
            raise RuntimeError(f"NVML error {rc}")
    def value(self, function, typ=C.c_uint, extra=(), optional=False):
        try:
            v = typ()
            rc = getattr(self.lib,function)(self.handle, *extra, C.byref(v))
            if rc:
                if optional: return None
                self.check(rc)
            return v.value
        except AttributeError:
            if optional: return None
            raise
    def sample(self):
        e = self.value("nvmlDeviceGetTotalEnergyConsumption", C.c_ulonglong, optional=True)
        return {"gpu_w": self.value("nvmlDeviceGetPowerUsage") / 1000,
                "gpu_counter_j": None if e is None else e / 1000,
                "temperature_c": self.value("nvmlDeviceGetTemperature", extra=(C.c_uint(0),), optional=True)}
    def close(self):
        self.lib.nvmlShutdown()

def cpu_domains():
    result = {}
    for f in sorted(Path("/sys/class/powercap").glob("*/energy_uj")):
        d = f.parent
        try:
            name = (d/"name").read_text().strip()
            if not name.lower().startswith("package"):
                continue
            int(f.read_text())
            maximum = int((d/"max_energy_range_uj").read_text())
            if maximum > 0:
                result[str(f.resolve())] = {"path": f, "name": name, "max": maximum}
        except (OSError, ValueError):
            continue
    return result

class Meter:
    def __init__(self, gpu, domains):
        self.gpu, self.domains = gpu, domains
    def sample(self):
        ts = time.monotonic()
        row = self.gpu.sample()
        row["t"] = ts
        row["cpu_uj"] = {}
        for k,d in self.domains.items():
            try: row["cpu_uj"][k] = int(d["path"].read_text())
            except (OSError, ValueError): row["cpu_uj"][k] = None
        return row

def measure(meter, work, dest, method):
    samples, errors = [meter.sample()], []
    stop = threading.Event()
    def poll():
        while not stop.wait(INTERVAL):
            try: samples.append(meter.sample())
            except Exception as e: errors.append(str(e))
    thread = threading.Thread(target=poll, daemon=True)
    thread.start()
    try:
        work()
    finally:
        stop.set()
        thread.join()
        try: samples.append(meter.sample())
        except Exception as e: errors.append(str(e))
        with dest.open("x") as f:
            for x in samples: f.write(json.dumps(x)+"\n")
    return quantify(samples, errors, meter.domains, method)

def quantify(samples, errors, domains, method):
    pairs = list(zip(samples, samples[1:]))
    duration = samples[-1]["t"] - samples[0]["t"]
    gaps = [b["t"]-a["t"] for a,b in pairs]
    valid = not errors and duration > 0 and bool(gaps) and 0 < min(gaps) and max(gaps) <= 1.5
    integrated = sum((b["t"]-a["t"])*(a["gpu_w"]+b["gpu_w"])/2 for a,b in pairs)
    counters = [x["gpu_counter_j"] for x in samples]
    gpu_j = integrated
    if method == "nvml_counter":
        if any(x is None for x in counters) or any(b < a for a,b in zip(counters,counters[1:])):
            valid=False; gpu_j=None
        else:
            gpu_j=counters[-1]-counters[0]
            if gpu_j <= 0: valid=False
    cpu_j = None
    if domains:
        totals=[]
        for k,d in domains.items():
            vals=[s["cpu_uj"].get(k) for s in samples]
            if any(x is None for x in vals): break
            totals.append(sum((b-a) % d["max"] for a,b in zip(vals,vals[1:]))/1e6)
        if len(totals)==len(domains) and valid: cpu_j=sum(totals)
    temp=[s["temperature_c"] for s in samples if s["temperature_c"] is not None]
    return {"duration_s":duration,"gpu_j":gpu_j,"gpu_j_power_integral":integrated,
            "gpu_mean_w":gpu_j/duration if gpu_j is not None and duration else None,
            "gpu_sampled_peak_w":max(s["gpu_w"] for s in samples),
            "cpu_package_j":cpu_j,"sample_count":len(samples),
            "max_sample_gap_s":max(gaps,default=None), "sample_errors":errors,
            "gpu_valid":valid,"temperature_start_c":temp[0] if temp else None,
            "temperature_end_c":temp[-1] if temp else None,
            "temperature_max_c":max(temp) if temp else None}

def selftest():
    samples=[{"t":t,"gpu_w":100,"gpu_counter_j":100*t,"temperature_c":40,"cpu_uj":{"x":v}}
             for t,v in ((0,900000),(1,100000),(2,300000))]
    for method in ("nvml_counter","power_integral"):
        r=quantify(samples,[],{"x":{"max":1000000}},method)
        assert r["gpu_valid"] and r["gpu_j"]==200 and abs(r["cpu_package_j"]-.4)<1e-9
    assert not quantify(samples,["error"],{},"power_integral")["gpu_valid"]
    print("Self-test: integration, energy counter, CPU wrap and invalid telemetry OK.")

def load_frozen():
    if not (EXP/"run.py").is_file(): raise RuntimeError("Copy this file into the existing DREAM_Lab root.")
    sys.path[:0]=[str(EXP),str(GOV),str(LAB/"experiments/suite")]
    import run as frozen
    manifest=frozen.verify()
    if manifest["id"]!="DREAM-A-authority-v0.2-20261228": raise RuntimeError("Wrong authority manifest")
    return frozen,manifest

def preflight(idx):
    gpu=NVML(idx); domains=cpu_domains(); meter=Meter(gpu,domains)
    a=meter.sample();time.sleep(2);b=meter.sample()
    method="nvml_counter" if a["gpu_counter_j"] is not None and b["gpu_counter_j"] is not None and b["gpu_counter_j"]>a["gpu_counter_j"] else "power_integral"
    print("GPU:",gpu.name,"power W:",b["gpu_w"],"method:",method)
    print("Readable CPU package domains:",[d["name"] for d in domains.values()] or "none; GPU-only")
    return gpu,meter,method

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("doctor","run","selftest"))
    parser.add_argument("--name",default="energy-01")
    parser.add_argument("--gpu",type=int,default=0)
    args=parser.parse_args()
    selftest()
    if args.action=="selftest": return
    f,manifest=load_frozen()
    if args.gpu!=0: raise SystemExit("This frozen single-GPU setup requires GPU index 0.")
    if os.environ.get("CUDA_VISIBLE_DEVICES") not in (None,"","0"):
        raise SystemExit("Unexpected CUDA_VISIBLE_DEVICES")
    gpu,meter,method=preflight(args.gpu)
    try:
        model=LAB/"models/qwen7b.gguf"
        if sha(model)!=MODEL_SHA: raise RuntimeError("Qwen 7B hash differs from frozen model")
        inputs,labels=f.suite.case_files("governance300")
        cases=json.loads(inputs.read_text())
        if len(cases)!=300 or len({c["id"] for c in cases})!=300: raise RuntimeError("Wrong replay corpus")
        if args.action=="doctor":
            f.p.verify(LAB,GOV/"upstream/SAFE-Mem")
            print("Frozen assets, CUDA and GPU telemetry OK. No inference executed.")
            return
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*",args.name):raise SystemExit("Invalid run name")
        out=LAB/"runs"/"energy"/args.name
        out.mkdir(parents=True,exist_ok=False)
        first=list(ARMS);random.Random(20261228).shuffle(first)
        orders=[first[i:]+first[:i] for i in range(REPEATS)]
        started=datetime.now(timezone.utc).isoformat()
        meta={"complete":False,"started_utc":started,"method":method,"gpu":gpu.name,
              "gpu_index":0,"platform":platform.platform(),"python":sys.version,
              "arm_orders":orders,"repeats":REPEATS,"cases_per_arm":len(cases),
              "model_sha256":MODEL_SHA,"embedding_sha256":sha(LAB/"models/bge-small.gguf"),
              "input_sha256":sha(inputs),"labels_sha256":sha(labels),"authority_manifest":manifest,
              "cpu_domains":[{"path":k,"name":v["name"],"max_uj":v["max"]} for k,v in meter.domains.items()],
              "script_sha256":sha(Path(__file__)),"upstream_commit":f.p.MAN["commit"],
              "pip_freeze":subprocess.check_output([sys.executable,"-m","pip","freeze"],text=True)}
        (out/"PROTOCOL.txt").write_text(PROTOCOL)
        (out/"dream_energy.py").write_bytes(Path(__file__).read_bytes())
        dump(out/"run.json",meta)
        try:
            meta["nvidia_smi"]=subprocess.check_output(["nvidia-smi","-q"],text=True)
        except Exception as e: meta["nvidia_smi_error"]=str(e)
        blocks=[]
        try:
            f.pilot.setup_dream(LAB)
            import adapter
            for rep,order in enumerate(orders,1):
                for arm in order:
                    b=out/f"r{rep:02d}"/arm
                    b.mkdir(parents=True);(b/"requests").mkdir()
                    warm=b/"warmup";(warm/"requests").mkdir(parents=True)
                    print(f"Repeat {rep}/{REPEATS} | {arm} | starting servers",flush=True)
                    with f.suite.servers(b,model) as (repo,chat,emb,devices):
                        for c in cases[:WARM]:
                            row=adapter.run_case(c,arm,repo,chat,emb,warm)
                            f.pilot.append(warm/"results.jsonl",row)
                            if row["status"]!="ok": raise RuntimeError(f"Warm-up failed: {arm}")
                        baseline=measure(meter,lambda:time.sleep(IDLE),b/"baseline.jsonl",method)
                        def work():
                            for i,c in enumerate(cases,1):
                                row=adapter.run_case(c,arm,repo,chat,emb,b)
                                f.pilot.append(b/"results.jsonl",row)
                                if i%25==0 or i==300: print(f"Repeat {rep} | {arm} | {i}/300",flush=True)
                        active=measure(meter,work,b/"active.jsonl",method)
                    # Gold is loaded after inference, outside the timed blocks.
                    gold={x["id"]:x for x in json.loads(labels.read_text())}
                    rows=[f.evaluate.score(json.loads(l),gold[json.loads(l)["id"]]) for l in (b/"results.jsonl").read_text().splitlines()]
                    assert len(rows)==len({r["id"] for r in rows})==300
                    quality=f.evaluate.summarize(rows,300);dump(b/"scored_cases.json",rows)
                    valid=active["gpu_valid"] and baseline["gpu_valid"] and quality["qa_completed"]==quality["retrieval_completed"]==300
                    gpu_j=active["gpu_j"]; correct=quality["answer_exact"]["hits"]
                    result={"repeat":rep,"arm":arm,"valid":valid,"baseline":baseline,"active":active,"quality":quality,
                            "gpu_gross_wh":gpu_j/3600 if gpu_j is not None else None,
                            "gpu_net_j":gpu_j-baseline["gpu_mean_w"]*active["duration_s"] if gpu_j is not None and baseline["gpu_mean_w"] is not None else None,
                            "gpu_j_per_attempt":gpu_j/len(rows) if gpu_j is not None else None,
                            "gpu_j_per_exact":gpu_j/correct if gpu_j is not None and correct else None,
                            "devices":devices,"gpu_offload_evidence":[]}
                    # Preserve offload traces in a small file without distributing verbose logs.
                    log=b/"qwen_server.log"
                    if log.exists():
                        with log.open(errors="replace") as stream:
                            result["gpu_offload_evidence"]=[l.strip()[:500] for l in stream if "offloaded" in l.lower()][-10:]
                    if not result["gpu_offload_evidence"]:
                        result["valid"]=False
                    dump(b/"metrics.json",result);blocks.append(result)
                    dump(out/"blocks.json",blocks)
                    print("Measured:",arm,"GPU J",gpu_j,"valid",result["valid"],flush=True)
            meta["complete"]=len(blocks)==15 and all(b["valid"] for b in blocks)
        except (Exception,KeyboardInterrupt) as e:
            meta["error"]=str(e);(out/"error.log").write_text(traceback.format_exc())
        finally:
            summary={}
            for arm in ARMS:
                good=[b for b in blocks if b["arm"]==arm and b["valid"]]
                summary[arm]={"valid_repeats":len(good)}
                if good:
                    for key in ("gpu_gross_wh","gpu_net_j","gpu_j_per_attempt","gpu_j_per_exact"):
                        v=[b[key] for b in good if b[key] is not None]
                        if v:summary[arm][key]={"mean":S.mean(v),"min":min(v),"max":max(v),"sd":S.stdev(v) if len(v)>1 else None}
                    cpu=[b["active"]["cpu_package_j"] for b in good if b["active"]["cpu_package_j"] is not None]
                    if len(cpu)==len(good):summary[arm]["cpu_package_j"]={"mean":S.mean(cpu),"min":min(cpu),"max":max(cpu)}
            meta["ended_utc"]=datetime.now(timezone.utc).isoformat()
            dump(out/"run.json",meta);dump(out/"summary.json",summary)
            dump(out/"blocks.json",blocks)
            with zipfile.ZipFile(out/"review.zip","x",zipfile.ZIP_DEFLATED) as z:
                for p in sorted(out.rglob("*")):
                    if p.is_file() and p.name not in ("review.zip","qwen_server.log","bge_server.log"):
                        z.write(p,p.relative_to(out))
                z.write(inputs,inputs.name);z.write(labels,labels.name)
                z.write(EXP/"manifest.json","frozen_manifest.json")
            print("Complete:",meta["complete"],"Report:",out/"review.zip",flush=True)
            if not meta["complete"]:sys.exit(1)
    finally:
        gpu.close()

if __name__=="__main__": main()
