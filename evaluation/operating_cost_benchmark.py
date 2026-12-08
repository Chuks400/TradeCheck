"""Synthetic operating-cost benchmark; no cloud calls unless --gemini-one is set."""
from __future__ import annotations
import argparse, contextlib, csv, datetime, json, platform, statistics, subprocess, sys, threading, time
from pathlib import Path
import psutil
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pymupdf
import gemini_ocr, qwen3_vl_ocr
from evaluation.scanned_holdout import CASES, build_case, pdf_bytes, score
from pdf_review import extract_bundle, apply_coverage
from llm_review import review_with_local_llm
from independent_ocr import windows_ocr

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

class Monitor:
    """Sample RSS and CPU-time deltas for benchmark Python + descendants and Ollama processes."""
    def __init__(self):
        self.proc = psutil.Process()
        self.initial = {}
        self.last = {}
        self.peak = dict(python=0, ollama=0, combined=0)
        self.sys_cpu = []
        self.sys_ram = []
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.loop, daemon=True)
    def sample(self, baseline=False, final=False):
        groups = {"python": [self.proc] + self.proc.children(recursive=True), "ollama": []}
        ollama = {}
        for p in psutil.process_iter(["name"]):
            if "ollama" in (p.info["name"] or "").lower():
                try:
                    for child in [p] + p.children(recursive=True):
                        ollama[child.pid] = child
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
        groups["ollama"] = list(ollama.values())
        sums = {}
        for name, processes in groups.items():
            sums[name] = 0
            for p in processes:
                try:
                    c = p.cpu_times()
                    n = (name, p.pid, p.create_time())
                    secs = c.user + c.system
                    if n not in self.initial:
                        self.initial[n] = secs if baseline else 0
                    self.last[n] = secs
                    sums[name] += p.memory_info().rss
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            self.peak[name] = max(self.peak[name], sums[name])
        self.peak["combined"] = max(self.peak["combined"], sum(sums.values()))
        self.sys_ram.append(psutil.virtual_memory().used / 1048576)
        cpu = psutil.cpu_percent(interval=None)
        if not baseline and not final:
            self.sys_cpu.append(cpu)
    def loop(self):
        # psutil's system CPU baseline is thread-local
        psutil.cpu_percent(interval=None)
        while not self.stop.wait(0.5):
            self.sample()
    def start(self):
        self.sample(baseline=True)
        self.thread.start()
    def finish(self):
        self.stop.set()
        self.thread.join()
        self.sample(final=True)
        return {
            **{f"{g}_cpu_seconds_sampled": round(sum(max(0, self.last[k]-self.initial[k]) for k in self.last if k[0]==g), 3) for g in ("python","ollama")},
            **{f"{g}_peak_rss_mib_sampled": round(v/1048576, 2) for g,v in self.peak.items()},
            "system_cpu_mean_percent_sampled": round(statistics.mean(self.sys_cpu),2) if self.sys_cpu else None,
            "system_cpu_peak_percent_sampled": max(self.sys_cpu) if self.sys_cpu else None,
            "system_ram_peak_mib_sampled": round(max(self.sys_ram),2),
            "periodic_cpu_samples": len(self.sys_cpu),
        }

def benchmark(case_name, pdfs, config, repeat, truth=None):
    calls = []
    independent = []
    original = {}
    for module in (gemini_ocr, qwen3_vl_ocr):
        original[module] = module.urlopen
        def instrument(opener, module):
            @contextlib.contextmanager
            def wrapped(*args, **kwargs):
                event = {"provider": "gemini" if module is gemini_ocr else "ollama", "request_seconds": None}
                calls.append(event)
                start = time.perf_counter()
                try:
                    with opener(*args, **kwargs) as response:
                        raw = response.read(2_000_000)
                        data = json.loads(raw.decode("utf-8"))
                        if module is gemini_ocr:
                            event["usage_metadata"] = data.get("usageMetadata", {})
                            event["finish_reasons"] = [x.get("finishReason") for x in data.get("candidates", [])]
                        else:
                            for k in ("total_duration","load_duration","prompt_eval_count","prompt_eval_duration","eval_count","eval_duration","done_reason"):
                                event[k] = data.get(k)
                        class Buffered:
                            def read(self, *a, **kw): return raw
                        yield Buffered()
                    event["response_received"] = True
                except Exception as exc:
                    event["response_received"] = False
                    event["error_type"] = type(exc).__name__
                    if hasattr(exc, "code"): event["http_status"] = exc.code
                    raise
                finally:
                    event["request_seconds"] = round(time.perf_counter()-start, 3)
            return wrapped
        module.urlopen = instrument(original[module], module)
    def gemini_guard(blob, kind):
        if config != "gemini_one" or any(c["provider"]=="gemini" for c in calls):
            raise gemini_ocr.GeminiUnavailable("Benchmark cloud request limit reached.")
        return gemini_ocr.transcribe_pdf(blob, kind)
    def independent_timed(blob):
        s = time.perf_counter()
        try: return windows_ocr(blob)
        finally: independent.append(round(time.perf_counter()-s, 3))
    row = {"timestamp_utc":utc(),"case":case_name,"configuration":config,"repeat":repeat}
    mon = Monitor()
    mon.start()
    start = time.perf_counter()
    try:
        texts, ocr, coverage = extract_bundle(pdfs, use_gemini=config=="gemini_one", transcriber=gemini_guard,
                                          use_local_vision=config=="qwen", independent_transcriber=independent_timed)
        result = apply_coverage(review_with_local_llm(texts["invoice"],texts["packing"],use_llm=False),ocr,coverage)
        row.update(wall_seconds=round(time.perf_counter()-start,5),
                   backend_ms=result["summary"]["processing_ms"], extraction_ms=ocr["extraction_ms"],
                   engine_ms=result["summary"]["review_engine_ms"], status=result["status"],
                   issues=len(result["issues"]), ocr_status=ocr["status"],
                   pages_total=sum(len(x) for x in ocr["page_coverage"].values()),
                   pages_native=sum(p["method"]=="native" for x in ocr["page_coverage"].values() for p in x),
                   pages_vision=len(ocr["pages_processed"]), local_stopped=ocr["local_vision_stopped_on_error"],
                   gemini_stopped=ocr["gemini_stopped_on_error"],
                   issue_codes=[x["code"] for x in result["issues"]])
        if truth is not None:
            sc=score(truth,result)
            row["field_score"]={k:v for k,v in sc.items() if k not in ("field_errors","field_mismatches","errors")}
    except Exception as exc:
        row.update(wall_seconds=round(time.perf_counter()-start,5),error=type(exc).__name__)
    finally:
        row.update(mon.finish())
        for module, opener in original.items(): module.urlopen=opener
    row["provider_calls"]=calls
    row["independent_ocr_seconds"]=independent
    return row

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gemini-one",action="store_true",help="Explicit opt-in: exactly one synthetic page, no retries.")
    parser.add_argument("--quick",action="store_true",help="Limit Qwen cases to H01, H02 and H05.")
    parser.add_argument("--qwen-only",action="store_true",help="Skip native trials.")
    parser.add_argument("--case",nargs="+",choices=[c[0] for c in CASES],help="Selected Qwen cases.")
    args=parser.parse_args()
    suffix=datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out=ROOT/"results"/"operating_cost_study"/f"detailed_{suffix}.json"
    out.parent.mkdir(exist_ok=True,parents=True)
    cases=[build_case(c) for c in CASES]
    b=psutil.sensors_battery()
    report={"timestamp_utc":utc(),"classification":"synthetic fixtures only","commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
            "platform":platform.system()+" "+platform.release(),"cpu":platform.processor(),"logical_cpus":psutil.cpu_count(),
            "ram_mib":round(psutil.virtual_memory().total/1048576,2),"power_plugged":getattr(b,"power_plugged",None),
            "battery_percent":getattr(b,"percent",None),"sample_interval_seconds":0.5,"monitor_revision":"ollama_descendants_v2",
            "notes":"Direct backend function calls, not browser upload/interaction. RSS sums can double-count shared pages; short-lived descendants may be missed. CPU time not energy. No power meter. Other Ollama workloads must be idle.",
            "gemini_model":gemini_ocr.MODEL,"local_model":qwen3_vl_ocr.DEFAULT_VISION_MODEL,"rows":[]}
    def run(name,pdfs,config,n,truth=None):
        row=benchmark(name,pdfs,config,n,truth)
        report["rows"].append(row)
        out.write_text(json.dumps(report,indent=2),encoding="utf-8")
        print(json.dumps({k:row.get(k) for k in ("case","configuration","repeat","wall_seconds","status","pages_vision","python_peak_rss_mib_sampled","ollama_peak_rss_mib_sampled","error")}),flush=True)
        print("SAVED",out.name,flush=True)
        return row
    if args.gemini_one:
        case=cases[-1]
        pdfs={k:pdf_bytes(case[k+"_pages"]) for k in ("invoice","packing")}
        run(case["id"],pdfs,"gemini_one",1,case)
    else:
        for name,pdfs,truth in ([] if args.qwen_only else [
            ("native_clean",{k:(ROOT/"samples"/f"clean_{k}.pdf").read_bytes() for k in ("invoice","packing")},None),
            ("native_multiline",{k:pdf_bytes(cases[0][k+"_pages"],force_native=True) for k in ("invoice","packing")},cases[0]),
            ("native_mismatch",{k:(ROOT/"samples"/f"quantity_error_{k}.pdf").read_bytes() for k in ("invoice","packing")},None)]):
            for n in range(1,6): run(name,pdfs,"native",n,truth)
        for case in cases:
            if args.quick and not case["id"].startswith(("H01","H02","H05")): continue
            if args.case and case["id"] not in args.case: continue
            pdfs={k:pdf_bytes(case[k+"_pages"]) for k in ("invoice","packing")}
            row=run(case["id"],pdfs,"qwen",1,case)
            if row.get("local_stopped") or row.get("error"): break

if __name__=="__main__": main()
