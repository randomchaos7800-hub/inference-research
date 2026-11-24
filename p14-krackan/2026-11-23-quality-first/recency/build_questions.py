#!/usr/bin/env python3
"""Builds questions.jsonl and verifies every question against its primary source(s).

Each question carries one or more sources: {url, fetch, ev}. `fetch` says how the source is
retrieved (gh API, HF raw README, raw HTML, stripped HTML text), `ev` is a list of regexes that
must ALL match the fetched text. A question is written with verified=true only if every source
is fetched and every evidence regex matches. Re-run to re-verify:  python3 build_questions.py
Run with -I style hygiene: this script only reads from the network, never executes fetched content.
"""
import json, re, subprocess, sys, html, urllib.request, urllib.error, os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "questions.jsonl")
UA = {"User-Agent": "Mozilla/5.0"}
_cache = {}
INDEX_URLS = {"https://mistral.ai/news", "https://lmstudio.ai/blog", "https://lmstudio.ai/changelog", "https://api-docs.deepseek.com/updates"}

def http(url, retry_jina=True):
    for u, ua in [(url, UA), (url, {"User-Agent": "curl/8.5.0"})] + ([("https://r.jina.ai/" + url, UA)] if retry_jina else []):
        try:
            body = urllib.request.urlopen(urllib.request.Request(u, headers=ua), timeout=45).read().decode("utf-8", "replace")
            if "not a bot" in body[:400]:   # anti-bot interstitial (git.kernel.org rejects browser UAs)
                continue
            return body
        except Exception:
            continue
    return None

def strip_html(t):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    return html.unescape(re.sub(r"\s+", " ", t))

def flatten_json(t):
    try:
        o = json.loads(t)
    except Exception:
        return t
    out = []
    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                out.append(str(k)); walk(v)
        elif isinstance(x, list):
            for v in x: walk(v)
        else:
            out.append(str(x))
    walk(o)
    # keep both raw (for "key":"value" regexes) and flattened text
    return t + " " + re.sub(r"\s+", " ", " ".join(out))

def hf_first_discussion(repo):
    best = None
    for p in range(0, 40):
        t = http(f"https://huggingface.co/api/models/{repo}/discussions?p={p}", False)
        if not t: break
        ds = json.loads(t).get("discussions", [])
        if not ds: break
        for d in ds:
            if best is None or d["createdAt"] < best: best = d["createdAt"]
    info = json.loads(http(f"https://huggingface.co/api/models/{repo}", False))
    return f"created={info.get('createdAt','')[:10]} firstdisc={(best or 'none')[:10]}"

def fetch(spec):
    if spec in _cache: return _cache[spec]
    kind, _, arg = spec.partition(":")
    if spec.startswith("http"):
        raw = http(spec); txt = strip_html(raw) if raw else None
    elif kind == "gh":
        r = subprocess.run(["gh", "api", arg], capture_output=True, text=True)
        txt = flatten_json(r.stdout) if r.returncode == 0 else None
    elif kind == "hf":
        txt = http(f"https://huggingface.co/{arg}/raw/main/README.md", False)
    elif kind == "hfdate":
        txt = hf_first_discussion(arg)
    elif kind == "raw":
        txt = http(arg)
    elif kind == "rawgh":
        txt = http(arg, False)
    elif kind == "json":
        raw = http(arg, False); txt = flatten_json(raw) if raw else None
    elif kind == "absent":   # URL is expected to 404
        try:
            urllib.request.urlopen(urllib.request.Request(arg, headers={"User-Agent": "curl/8.5.0"}), timeout=30); txt = "STATUS 200"
        except urllib.error.HTTPError as e:
            txt = f"STATUS {e.code}"
        except Exception as e:
            txt = None
    else:
        txt = None
    _cache[spec] = txt
    return txt

def S(url, ev, fetch_as=None, neg=None, split=None):
    """split: regex marking the start of a card/entry on an index page. When given, ALL ev regexes must match
    inside ONE card (text from one split marker to the next), so evidence cannot bridge adjacent cards."""
    return {"url": url, "fetch": fetch_as or url, "ev": ev, "neg": neg or [], "split": split}

QS = []
def Q(month, cat, q, answer, accept, stale, srcs, date, basis="release/news page", kind="true"):
    QS.append(dict(month=month, category=cat, question=q, answer=answer, accept=accept, stale=stale,
                   srcs=srcs, event_date=date, date_basis=basis, kind=kind, tests={"ok": [], "no": []}, revised=None))

GH = "https://github.com/ggml-org/llama.cpp/pull/"
def llpr(n): return "gh:repos/ggml-org/llama.cpp/pulls/%d" % n
def kt(v, date): return S("https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v%s" % v,
                          [r"tag date %s" % date, r"Linux %s\b" % re.escape(v)], None)
def mesa(v, date): return S("https://docs.mesa3d.org/relnotes/%s.0.html" % v, [r"Mesa %s\.0 Release Notes / %s" % (re.escape(v), date)])
def plasma(v, date): return S("https://kde.org/announcements/plasma/6/%s.0/" % v, [r"published_time\" content=\"%s" % date], "raw:https://kde.org/announcements/plasma/6/%s.0/" % v)
def hfm(repo, ev, month): return [S("https://huggingface.co/%s" % repo, ev, "hf:%s" % repo),
                                  S("https://huggingface.co/%s/discussions" % repo, [r"created=%s.*firstdisc=%s" % (month, month)], "hfdate:%s" % repo)]
HFB = "hf-repo-created and earliest HF discussion both fall in this month (public by then)"

# ---------------------------------------------------------------- 2025-09
Q("2025-09","llama.cpp","In September 2025 llama.cpp merged a complete rewrite of the llama-server web UI. Which JavaScript framework is the new UI built on?",
  "SvelteKit (Svelte 5)",[r"svelte"],[r"\breact\b"],
  [S(GH+"14839",[r"SvelteKit-based WebUI",r"\"merged_at\":\s*\"2025-09-17"],llpr(14839))],"2025-09-17")
Q("2025-09","kernel","Which Linux mainline kernel version did Linus Torvalds release on 2025-09-28?",
  "6.17",[r"\b6\.17\b"],[r"\b6\.16\b"],[kt("6.17","2025-09-28")],"2025-09-28")
Q("2025-09","model-release","DeepSeek-V3.2-Exp (Sept 2025) introduced a new attention mechanism to cut long-context cost. What is it called?",
  "DeepSeek Sparse Attention (DSA)",[r"sparse attention",r"\bDSA\b"],[r"\bMLA\b",r"multi-?head latent",r"native sparse"],
  [S("https://huggingface.co/deepseek-ai/DeepSeek-V3.2-Exp",[r"introducing DeepSeek Sparse Attention"],"hf:deepseek-ai/DeepSeek-V3.2-Exp"),
   S("https://api-docs.deepseek.com/updates",[r"Date: 2025-09-29 .{0,5}DeepSeek-V3\.2-Exp"])],"2025-09-29","DeepSeek API change log")
Q("2025-09","model-release","How many tokens is the context window of Z.ai's GLM-4.6 (released end of Sept 2025)?",
  "200K tokens (up from 128K in GLM-4.5)",[r"\b200\s?[kK]\b",r"200,?000"],[r"\b128\s?[kK]\b",r"128,?000",r"131,?072"],
  hfm("zai-org/GLM-4.6",[r"expanded from 128K to 200K"],"2025-09"),"2025-09-30",HFB)
Q("2025-09","model-release","In Qwen3-Next-80B-A3B (Sept 2025), each repeating block mixes Gated DeltaNet layers and Gated Attention layers. How many Gated DeltaNet layers per one Gated Attention layer?",
  "3 (a 3:1 ratio)",[r"\b3\s*(:|to|-)\s*1\b",r"^\W*(3|three)\b",r"\bthree\b"],[r"\b(7|8)\s*(:|to)\s*1\b"],
  hfm("Qwen/Qwen3-Next-80B-A3B-Instruct",[r"12 \\\* \(3 \\\* \(Gated DeltaNet -> MoE\) -> 1 \\\* \(Gated Attention"],"2025-09"),"2025-09-10",HFB)
Q("2025-09","inference-tool","What headline feature did Ollama v0.12.0 (18 Sept 2025) introduce?",
  "Cloud models (run on Ollama's hosted datacenter GPUs)",[r"cloud"],[],
  [S("https://github.com/ollama/ollama/releases/tag/v0.12.0",[r"Cloud models",r"\"published_at\":\s*\"2025-09-18"],"gh:repos/ollama/ollama/releases/tags/v0.12.0")],"2025-09-18")

# ---------------------------------------------------------------- 2025-10
Q("2025-10","distro","Which openSUSE Leap version, released 1 Oct 2025, replaced YaST with the Agama installer?",
  "Leap 16.0",[r"\b16(\.0)?\b"],[r"\b15\.[0-9]\b"],
  [S("https://news.opensuse.org/2025/10/01/next-chapter-opens-with-leap-release/",[r"Leap 16",r"Agama",r"01\. Oct 2025|October 1, 2025|Oct 01, 2025|2025-10-01|1\. Oct 2025"])],"2025-10-01")
Q("2025-10","amd-rocm","AMD's ROCm 7.9.0 technology preview (Oct 2025) introduced a new modular build and release system. What is it named?",
  "TheRock",[r"therock",r"the rock"],[],
  [S("https://github.com/ROCm/ROCm/releases/tag/therock-7.9.0",[r"TheRock",r"\"published_at\":\s*\"2025-10-20"],"gh:repos/ROCm/ROCm/releases/tags/therock-7.9.0")],"2025-10-20")
Q("2025-10","model-release","MiniMax-M2 (Oct 2025): how many total parameters, and how many are active per token?",
  "230B total, 10B active",[r"(?s)(?=.*\b230\s*(B|billion))(?=.*\b10\s*(B|billion))"],[r"(?s)(?=.*\b456\s*B)(?=.*45\.9)"],
  hfm("MiniMaxAI/MiniMax-M2",[r"230 billion total parameters with 10 billion active"],"2025-10"),"2025-10-27",HFB)
Q("2025-10","desktop","Which KDE Plasma release shipped on 21 Oct 2025?",
  "Plasma 6.5",[r"\b6\.5\b"],[r"\b6\.4\b"],[plasma("6.5","2025-10-21")],"2025-10-21")
Q("2025-10","llama.cpp","In Oct 2025 llama.cpp merged an experimental new ggml backend for which Qualcomm hardware block?",
  "Hexagon NPU (Snapdragon)",[r"hexagon"],[],
  [S(GH+"16547",[r"ggml-hexagon backend for the Hexagon NPU",r"\"merged_at\":\s*\"2025-10-22"],llpr(16547))],"2025-10-22")
Q("2025-10","inference-tool","vLLM v0.11.0 (2 Oct 2025) finished removing which legacy engine, leaving only the V1 engine?",
  "The V0 engine",[r"\bV0\b"],[],
  [S("https://github.com/vllm-project/vllm/releases/tag/v0.11.0",[r"completes the removal of V0 engine",r"\"published_at\":\s*\"2025-10-02"],"gh:repos/vllm-project/vllm/releases/tags/v0.11.0")],"2025-10-02")

# ---------------------------------------------------------------- 2025-11
Q("2025-11","gpu-stack","Which Mesa release came out on 2025-11-14?",
  "Mesa 25.3 (25.3.0)",[r"25\.3"],[r"25\.2"],[mesa("25.3","2025-11-14")],"2025-11-14")
Q("2025-11","kernel","Which kernel release, tagged on 30 Nov 2025, became the 2025 long-term-support (LTS) kernel?",
  "Linux 6.18",[r"\b6\.18\b"],[r"\b6\.12\b",r"\b6\.17\b"],
  [kt("6.18","2025-11-30"),S("https://www.kernel.org/releases.json",[r"\"moniker\":\s*\"longterm\",\s*\"version\":\s*\"6\.18\."],"json:https://www.kernel.org/releases.json")],"2025-11-30")
Q("2025-11","lab-launch","Which Google flagship Gemini model generation launched on 18 Nov 2025?",
  "Gemini 3 (Gemini 3 Pro)",[r"gemini[ -]?3(\.0)?\b(?!\.\d)"],[r"gemini[ -]?2\.[05]"],
  [S("https://blog.google/products/gemini/gemini-3/",[r"Nov 18, 2025",r"Gemini 3"])],"2025-11-18")
Q("2025-11","lab-launch","Name the Anthropic Opus-class model released on 24 Nov 2025.",
  "Claude Opus 4.5",[r"opus[ -]?4[\. -]?5"],[r"opus[ -]?4(\.1)?\b(?![\. -]?5)",r"sonnet[ -]?4\.5"],
  [S("https://www.anthropic.com/news/claude-opus-4-5",[r"Nov 24, 2025",r"Claude Opus 4\.5"])],"2025-11-24")
Q("2025-11","model-release","Moonshot's Kimi K2 Thinking (Nov 2025) is released natively in which weight quantization format?",
  "INT4",[r"int-?4",r"4-?bit"],[r"fp8",r"bf16",r"fp16"],
  hfm("moonshotai/Kimi-K2-Thinking",[r"native INT4 quantization"],"2025-11"),"2025-11-06",HFB)
Q("2025-11","llama.cpp","In which month and year did llama.cpp's release build counter first pass b7000?",
  "November 2025 (b6999 and b7002 were both tagged 2025-11-09)",[r"nov(ember)?\.?,? 2025",r"2025-11",r"11/2025"],[r"oct(ober)?\.?,? 2025",r"2025-10",r"dec(ember)?\.?,? 2025",r"2025-12"],
  [S("https://github.com/ggml-org/llama.cpp/releases/tag/b6999",[r"\"published_at\":\s*\"2025-11-09"],"gh:repos/ggml-org/llama.cpp/releases/tags/b6999"),
   S("https://github.com/ggml-org/llama.cpp/releases/tag/b7002",[r"\"published_at\":\s*\"2025-11-09"],"gh:repos/ggml-org/llama.cpp/releases/tags/b7002")],"2025-11-09")
Q("2025-11","distro","In Nov 2025 openSUSE Tumbleweed changed its default boot loader (YaST installs) from classic GRUB2 to which variant?",
  "GRUB2-BLS",[r"grub2?-?bls",r"\bBLS\b"],[],
  [S("https://news.opensuse.org/2025/11/13/tw-grub2-bls/",[r"GRUB2-BLS in openSUSE Tumbleweed is now the default",r"13\. Nov 2025"])],"2025-11-13")

# ---------------------------------------------------------------- 2025-12
Q("2025-12","llama.cpp","The Dec 2025 llama-server 'router mode' change lets one server load and unload many models on demand. Which option points it at a directory of models?",
  "--models-dir",[r"models-dir"],[],
  [S(GH+"17470",[r"llama-server --models-dir",r"\"merged_at\":\s*\"2025-12-01"],llpr(17470))],"2025-12-01")
Q("2025-12","llama.cpp","Which llama.cpp flag, merged in Dec 2025, automatically adjusts unset parameters (context size, GPU layers) to fit device memory?",
  "--fit",[r"(^|\s|`)--?fit\b"],[r"--?(ngl|n-gpu-layers)"],
  [S(GH+"16653",[r"automatically set parameters.*maximizes GPU utilization",r"\"merged_at\":\s*\"2025-12-15"],llpr(16653)),
   S("https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md",[r"-fit, --fit \[on\\\|off\]"],"rawgh:https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/README.md")],"2025-12-15")
Q("2025-12","lab-launch","Name the OpenAI model released on 11 Dec 2025.",
  "GPT-5.2",[r"gpt[- ]?5\.2"],[r"gpt[- ]?5\.1",r"gpt[- ]?5\b(?!\.)"],
  [S("https://openai.com/index/introducing-gpt-5-2/",[r"December 11, 2025",r"GPT-5\.2"])],"2025-12-11")
Q("2025-12","model-release","Mistral 3 (2 Dec 2025) included a small dense Ministral 3 family. In which three sizes (billions of parameters)?",
  "3B, 8B and 14B",[r"(?s)(?=.*\b3\s*B)(?=.*\b8\s*B)(?=.*\b14\s*B)"],[r"(?s)(?=.*\b7\s*B)"],
  [S("https://mistral.ai/news/mistral-3",[r"December 2, 2025",r"three model sizes: 3B, 8B, and 14B"])],"2025-12-02")
Q("2025-12","model-release","Alongside DeepSeek-V3.2 (1 Dec 2025), DeepSeek released a high-compute reasoning variant. What is its name?",
  "DeepSeek-V3.2-Speciale",[r"speciale"],[],
  [S("https://api-docs.deepseek.com/updates",[r"Date: 2025-12-01 .{0,5}DeepSeek-V3\.2 .{0,60}DeepSeek-V3\.2-Speciale"])],"2025-12-01","DeepSeek API change log")
Q("2025-12","model-release","Mistral's Devstral 2 coding model (Dec 2025): how many parameters in the flagship model?",
  "123B",[r"\b123\s*B"],[],
  [S("https://huggingface.co/mistralai/Devstral-2-123B-Instruct-2512",[r"123B"],"hf:mistralai/Devstral-2-123B-Instruct-2512"),
   S("https://mistral.ai/news",[r"Introducing: Devstral 2 and Mistral Vibe CLI\. December 9, 2025"])],"2025-12-09")

# ---------------------------------------------------------------- 2026-01
Q("2026-01","amd-rocm","Which ROCm release shipped on 23 Jan 2026?",
  "ROCm 7.2.0",[r"7\.2(\.0)?\b"],[r"7\.1(\.\d)?\b"],
  [S("https://github.com/ROCm/ROCm/releases/tag/rocm-7.2.0",[r"The release notes provide a summary of notable changes since the previous ROCm release",r"\"name\":\s*\"ROCm 7\.2\.0 Release",r"\"published_at\":\s*\"2026-01-23"],"gh:repos/ROCm/ROCm/releases/tags/rocm-7.2.0")],"2026-01-23")
Q("2026-01","inference-tool","LM Studio 0.4.0 (28 Jan 2026) introduced a standalone headless daemon. What is it called?",
  "llmster",[r"llmster"],[],
  [S("https://lmstudio.ai/blog/0.4.0",[r"Jan 28, 2026",r"llmster"])],"2026-01-28")
Q("2026-01","inference-tool","In vLLM v0.14.0 (20 Jan 2026) which scheduler feature became enabled by default (with --no-async-scheduling to turn it off)?",
  "Async scheduling",[r"async(hronous)?[ -]?scheduling"],[],
  [S("https://github.com/vllm-project/vllm/releases/tag/v0.14.0",[r"Async scheduling is now enabled by default",r"--no-async-scheduling",r"\"published_at\":\s*\"2026-01-20"],"gh:repos/vllm-project/vllm/releases/tags/v0.14.0")],"2026-01-20")
Q("2026-01","model-release","Z.ai's GLM-4.7-Flash (Jan 2026): what is its total/active parameter configuration?",
  "30B total, ~3B active (30B-A3B MoE)",[r"(?s)(?=.*\b30\s*B)(?=.*\b3\s*B)"],[],
  hfm("zai-org/GLM-4.7-Flash",[r"30B-A3B MoE model"],"2026-01"),"2026-01-19",HFB)
Q("2026-01","model-release","Google's TranslateGemma translation models (Jan 2026) are built on which Gemma generation?",
  "Gemma 3",[r"gemma[ -]?3\b"],[r"gemma[ -]?2\b"],
  [S("https://github.com/ollama/ollama/releases/tag/v0.14.2",[r"TranslateGemma",r"built on Gemma 3",r"\"published_at\":\s*\"2026-01-16"],"gh:repos/ollama/ollama/releases/tags/v0.14.2")],"2026-01-16")

# ---------------------------------------------------------------- 2026-02
Q("2026-02","kernel","Which Linux kernel version did Linus Torvalds release on 2026-02-08?",
  "6.19",[r"\b6\.19\b"],[r"\b6\.18\b"],[kt("6.19","2026-02-08")],"2026-02-08")
Q("2026-02","gpu-stack","What version number did Mesa use for its first release of 2026 (tagged 2026-02-11), after 25.3?",
  "26.0 (26.0.0); the 25.x series ended at 25.3",[r"26\.0"],[r"25\.[34]"],[mesa("26.0","2026-02-11")],"2026-02-11")
Q("2026-02","desktop","Which KDE Plasma release shipped on 17 Feb 2026?",
  "Plasma 6.6",[r"\b6\.6\b"],[r"\b6\.5\b"],[plasma("6.6","2026-02-17")],"2026-02-17")
Q("2026-02","model-release","GLM-5 (Feb 2026): how many total and active parameters?",
  "744B total, 40B active (GLM-4.5/4.6 were 355B/32B)",[r"(?s)(?=.*\b744)(?=.*\b40\s*B)"],[r"(?s)(?=.*\b355)(?=.*\b32\s*B)"],
  hfm("zai-org/GLM-5",[r"355B parameters \(32B active\) to 744B parameters \(40B active\)"],"2026-02"),"2026-02-11",HFB)
Q("2026-02","model-release","Alibaba's flagship open-weight Qwen3.5 model (Feb 2026): total and active parameters?",
  "397B total, 17B active (Qwen3.5-397B-A17B)",[r"(?s)(?=.*\b397)(?=.*\b17\s*B)"],[r"(?s)(?=.*\b235)(?=.*\b22\s*B)"],
  hfm("Qwen/Qwen3.5-397B-A17B",[r"397B in total and 17B activated"],"2026-02"),"2026-02-16",HFB)
Q("2026-02","llama.cpp","In which month did llama.cpp's release build counter first pass b8000?",
  "February 2026 (b8001 was tagged 2026-02-11)",[r"feb(ruary)?\.?,? 2026",r"2026-02",r"02/2026"],[r"jan(uary)?\.?,? 2026",r"2026-01",r"mar(ch)?\.?,? 2026",r"2026-03"],
  [S("https://github.com/ggml-org/llama.cpp/releases/tag/b8001",[r"\"published_at\":\s*\"2026-02-11"],"gh:repos/ggml-org/llama.cpp/releases/tags/b8001")],"2026-02-11")
Q("2026-02","inference-tool","Ollama v0.15.3 (1 Feb 2026) renamed `ollama launch clawdbot` to what?",
  "ollama launch openclaw",[r"openclaw"],[r"clawdbot"],
  [S("https://github.com/ollama/ollama/releases/tag/v0.15.3",[r"Renamed `ollama launch clawdbot` to `ollama launch openclaw`",r"\"published_at\":\s*\"2026-02-01"],"gh:repos/ollama/ollama/releases/tags/v0.15.3")],"2026-02-01")

# ---------------------------------------------------------------- 2026-03
Q("2026-03","model-release","NVIDIA Nemotron 3 Super (March 2026): total and active parameters?",
  "120B total, 12B active (120B-A12B)",[r"(?s)(?=.*\b120\s*B)(?=.*\b12\s*B)"],[r"(?s)(?=.*\b30\s*B)(?=.*\b3\s*B)"],
  [S("https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16",[r"120B",r"12B"],"hf:nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16"),
   S(GH+"20411",[r"Nemotron 3 Super",r"\"merged_at\":\s*\"2026-03-11"],llpr(20411))],"2026-03-11")
Q("2026-03","inference-tool","Ollama v0.19.0 (27 Mar 2026) made which Apple-developed ML framework the engine for Apple Silicon?",
  "MLX",[r"\bmlx\b"],[r"\bmetal\b(?!.*mlx)"],
  [S("https://github.com/ollama/ollama/releases/tag/v0.19.0",[r"powered by MLX on Apple Silicon",r"\"published_at\":\s*\"2026-03-27"],"gh:repos/ollama/ollama/releases/tags/v0.19.0")],"2026-03-27")
Q("2026-03","amd-rocm","Which ROCm release followed 7.2.0 on 25 Mar 2026?",
  "ROCm 7.2.1",[r"7\.2\.1\b"],[r"7\.2\.0\b",r"\b7\.3\b"],
  [S("https://github.com/ROCm/ROCm/releases/tag/rocm-7.2.1",[r"\"published_at\":\s*\"2026-03-25",r"7\.2\.1"],"gh:repos/ROCm/ROCm/releases/tags/rocm-7.2.1")],"2026-03-25")
Q("2026-03","model-release","Mistral Small 4 (16 Mar 2026): how many total parameters (it is an MoE)?",
  "119B total (6.5B active)",[r"\b119\s*B"],[r"\b24\s*B"],
  [S("https://huggingface.co/mistralai/Mistral-Small-4-119B-2603",[r"119B parameters",r"6\.5B activated"],"hf:mistralai/Mistral-Small-4-119B-2603"),
   S("https://mistral.ai/news",[r"Introducing Mistral Small 4 March 16, 2026"])],"2026-03-16")
Q("2026-03","inference-tool","LM Studio's 18 Mar 2026 blog post showed how to use LM Studio models with which Anthropic coding CLI?",
  "Claude Code",[r"claude code"],[],
  [S("https://lmstudio.ai/blog",[r"Mar 18, 2026\s*Use your LM Studio Models in Claude Code"])],"2026-03-18")

# ---------------------------------------------------------------- 2026-04
Q("2026-04","kernel","Which Linux version number followed 6.19 (released 2026-04-12)?",
  "Linux 7.0",[r"\b7\.0\b"],[r"\b6\.20\b"],[kt("7.0","2026-04-12")],"2026-04-12")
Q("2026-04","model-release","Under which licence did Google release the Gemma 4 weights (2 Apr 2026)?",
  "Apache 2.0",[r"apache"],[r"gemma (terms|license|licence)",r"gemma terms of use"],
  [S("https://opensource.googleblog.com/2026/03/gemma-4-expanding-the-gemmaverse-with-apache-20.html",[r"April 2, 2026",r"Apache 2\.0"])],"2026-04-02")
Q("2026-04","model-release","Gemma 4 (April 2026): how large is the biggest dense model?",
  "31B",[r"\b31\s*B"],[r"\b27\s*B"],
  [S("https://huggingface.co/google/gemma-4-31B-it",[r"30\.7B"],"hf:google/gemma-4-31B-it"),
   S("https://github.com/ollama/ollama/releases/tag/v0.20.0",[r"Gemma 4",r"\"published_at\":\s*\"2026-04-02"],"gh:repos/ollama/ollama/releases/tags/v0.20.0")],"2026-04-02")
Q("2026-04","model-release","DeepSeek-V4-Pro (Apr 2026): total and activated parameters?",
  "1.6T total, 49B active",[r"(?s)(?=.*(1\.6\s*T|1,?600\s*B))(?=.*\b49\s*B)"],[r"(?s)(?=.*(671|685)\s*B)(?=.*\b37\s*B)"],
  [S("https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro",[r"1\.6T parameters \(49B activated\)"],"hf:deepseek-ai/DeepSeek-V4-Pro"),
   S("https://api-docs.deepseek.com/updates",[r"Date: 2026-04-24 .{0,5}DeepSeek-V4"])],"2026-04-24","DeepSeek API change log")
Q("2026-04","model-release","How many transformer layers does Qwen3.6-35B-A3B (Apr 2026) have?",
  "40 layers",[r"\b40\b"],[r"\b48\b"],
  [S("https://huggingface.co/Qwen/Qwen3.6-35B-A3B",[r"Number of Layers: 40",r"Number of Experts: 256"],"hf:Qwen/Qwen3.6-35B-A3B"),
   S("https://huggingface.co/Qwen/Qwen3.6-35B-A3B/discussions",[r"created=2026-04-15.*firstdisc=2026-04"],"hfdate:Qwen/Qwen3.6-35B-A3B")],"2026-04-15","task brief (2026-04-15) + HF created/discussions")

# ---------------------------------------------------------------- 2026-05
Q("2026-05","llama.cpp","What does 'MTP' stand for in the May 2026 llama.cpp PR that added speculative decoding from a model's own built-in draft heads?",
  "Multi-Token Prediction",[r"multi[- ]?token prediction"],[],
  [S(GH+"22673",[r"MTP \(Multi Token Prediction\)",r"\"merged_at\":\s*\"2026-05-16"],llpr(22673))],"2026-05-16")
Q("2026-05","gpu-stack","Which Mesa release came out on 2026-05-06?",
  "Mesa 26.1 (26.1.0)",[r"26\.1"],[r"26\.0"],[mesa("26.1","2026-05-06")],"2026-05-06")
Q("2026-05","amd-rocm","Which ROCm 7.2.x point release shipped on 29 May 2026 (the last of the 7.2 production series)?",
  "ROCm 7.2.4",[r"7\.2\.4\b"],[r"7\.2\.[0-3]\b"],
  [S("https://github.com/ROCm/ROCm/releases/tag/rocm-7.2.4",[r"\"published_at\":\s*\"2026-05-29"],"gh:repos/ROCm/ROCm/releases/tags/rocm-7.2.4")],"2026-05-29")
Q("2026-05","lab-launch","Which Gemini model did Google launch at I/O on 19 May 2026?",
  "Gemini 3.5 Flash",[r"3\.5"],[r"gemini[ -]?3(\.1)?\b(?!\.5)",r"2\.5"],
  [S("https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-5/",[r"May 19, 2026",r"Gemini 3\.5 Flash"])],"2026-05-19")
Q("2026-05","model-release","Mistral Medium 3.5 (22 May 2026) is a dense model of how many parameters?",
  "128B",[r"\b128\s*B"],[],
  [S("https://huggingface.co/mistralai/Mistral-Medium-3.5-128B",[r"dense 128B model"],"hf:mistralai/Mistral-Medium-3.5-128B"),
   S("https://mistral.ai/news",[r"Introducing Mistral Medium 3\.5.{0,200}May 22, 2026"])],"2026-05-22")

# ---------------------------------------------------------------- 2026-06
Q("2026-06","kernel","Which Linux kernel version did Linus Torvalds release on 2026-06-14?",
  "7.1",[r"\b7\.1\b"],[r"\b7\.0\b"],[kt("7.1","2026-06-14")],"2026-06-14")
Q("2026-06","desktop","Which KDE Plasma release shipped on 16 Jun 2026?",
  "Plasma 6.7",[r"\b6\.7\b"],[r"\b6\.6\b"],[plasma("6.7","2026-06-16")],"2026-06-16")
Q("2026-06","model-release","NVIDIA Nemotron 3 Ultra (June 2026): total and active parameters?",
  "550B total, 55B active (550B-A55B)",[r"(?s)(?=.*\b550\s*B)(?=.*\b55\s*B)"],[r"(?s)(?=.*\b120\s*B)(?=.*\b12\s*B)"],
  [S("https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16",[r"550B",r"55B"],"hf:nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16"),
   S("https://github.com/ollama/ollama/releases/tag/v0.30.4",[r"Nemotron-3-Ultra",r"\"published_at\":\s*\"2026-06-03"],"gh:repos/ollama/ollama/releases/tags/v0.30.4")],"2026-06-03")
Q("2026-06","model-release","MiniMax-M3 (June 2026): approximate total and active parameters?",
  "~428B total, ~23B active",[r"(?s)(?=.*42[78]\s*B)(?=.*\b23\s*B)"],[r"(?s)(?=.*\b230\s*B)(?=.*\b10\s*B)"],
  hfm("MiniMaxAI/MiniMax-M3",[r"~428B parameters and ~23B activated parameters"],"2026-06"),"2026-06-02",HFB)
Q("2026-06","model-release","What context window does Z.ai's GLM-5.2 (16 Jun 2026) advertise?",
  "1M tokens",[r"\b1\s?M\b",r"1,?000,?000",r"one million",r"1 million"],[r"\b200\s?[kK]\b",r"\b128\s?[kK]\b"],
  hfm("zai-org/GLM-5.2",[r"solid 1M-token context"],"2026-06"),"2026-06-16",HFB)

# ---------------------------------------------------------------- 2026-07
Q("2026-07","amd-rocm","After ROCm 7.2.4, what version number did AMD give the next production ROCm Core SDK release (16 Jul 2026), which moved ROCm onto TheRock?",
  "ROCm 7.14.0",[r"7\.14"],[r"\b7\.3\b",r"7\.2\.5"],
  [S("https://github.com/ROCm/ROCm/releases/tag/rocm-7.14.0",[r"ROCm Core SDK 7\.14\.0",r"transitions ROCm to .{0,30}TheRock",r"\"published_at\":\s*\"2026-07-16"],"gh:repos/ROCm/ROCm/releases/tags/rocm-7.14.0")],"2026-07-16")
Q("2026-07","inference-tool","What name did LM Studio give the AI-agent product it launched in July 2026?",
  "LM Studio Bionic",[r"bionic"],[],
  [S("https://lmstudio.ai/blog/introducing-lm-studio-bionic",[r"Jul 16, 2026",r"LM Studio Bionic"])],"2026-07-16")
Q("2026-07","llama.cpp","Which new quantization type did llama.cpp add (CPU first, 2026-07-07) to support the ternary Bonsai models?",
  "Q2_0",[r"q2_?0"],[r"q2_k",r"iq2"],
  [S(GH+"24448",[r"Q2_0 quantization support",r"Ternary Bonsai",r"\"merged_at\":\s*\"2026-07-07"],llpr(24448))],"2026-07-07")
Q("2026-07","inference-tool","In Ollama v0.32.0 (11 Jul 2026), what does running plain `ollama` with no arguments now launch?",
  "An interactive agent that helps you code and delegate work",[r"agent"],[r"help|usage|server"],
  [S("https://github.com/ollama/ollama/releases/tag/v0.32.0",[r"running `ollama` now launches an agent",r"\"published_at\":\s*\"2026-07-11"],"gh:repos/ollama/ollama/releases/tags/v0.32.0")],"2026-07-11")
Q("2026-07","llama.cpp","In which month did llama.cpp's release build counter reach b10000?",
  "July 2026 (b10000 was tagged 2026-07-14)",[r"jul(y)?\.?,? 2026",r"2026-07",r"07/2026"],[r"jun(e)?\.?,? 2026",r"2026-06",r"aug(ust)?\.?,? 2026",r"2026-08"],
  [S("https://github.com/ggml-org/llama.cpp/releases/tag/b10000",[r"\"published_at\":\s*\"2026-07-14"],"gh:repos/ggml-org/llama.cpp/releases/tags/b10000")],"2026-07-14")

# ---------------------------------------------------------------- 2026-08
Q("2026-08","gpu-stack","Which Mesa release came out on 2026-08-05?",
  "Mesa 26.2 (26.2.0)",[r"26\.2"],[r"26\.1"],[mesa("26.2","2026-08-05")],"2026-08-05")
Q("2026-08","kernel","Which Linux kernel version did Linus Torvalds release on 2026-08-16?",
  "7.2",[r"\b7\.2\b"],[r"\b7\.1\b"],[kt("7.2","2026-08-16")],"2026-08-16")
Q("2026-08","model-release","Qwen3.8's largest open-weight model (Aug 2026): total and active parameters?",
  "2.4T total, 95B active (Qwen3.8-2.4T-A95B)",[r"(?s)(?=.*2\.4\s*T)(?=.*\b95\s*B)"],[r"(?s)(?=.*\b397)(?=.*\b17\s*B)"],
  hfm("Qwen/Qwen3.8-2.4T-A95B",[r"Qwen3\.8-2\.4T-A95B"],"2026-08"),"2026-08-08",HFB)
Q("2026-08","model-release","Z.ai's GLM-5.3-Flash (Aug 2026): total and active parameters?",
  "320B total, 18B active",[r"(?s)(?=.*\b32[01]\s*B)(?=.*\b18\s*B)"],[r"(?s)(?=.*\b744)(?=.*\b40\s*B)"],
  hfm("zai-org/GLM-5.3-Flash",[r"320B total parameters and just 18B active"],"2026-08"),"2026-08-25",HFB)
Q("2026-08","llama.cpp","What internal architecture name does llama.cpp use for Qwen3.8-Flash-Next (support merged 2026-08-27)?",
  "qwen4exp",[r"qwen4[_ -]?exp"],[r"qwen3(next|5|moe)"],
  [S(GH+"27742",[r"Qwen3\.8-Flash-Next \(qwen4exp\)",r"\"merged_at\":\s*\"2026-08-27"],llpr(27742))],"2026-08-27")
Q("2026-08","model-release","Ornith-1.5 (Aug 2026): Ornith-1.0 was built on top of which two open model families?",
  "Qwen3.5 and Gemma 4",[r"(?s)(?=.*qwen)(?=.*gemma)"],[],
  hfm("ornith-ai/Ornith-1.5-35B-A3B",[r"developed on top of Qwen3\.5 and Gemma4"],"2026-08"),"2026-08-18",HFB)

# ---------------------------------------------------------------- 2026-09
Q("2026-09","model-release","DeepSeek-V4.1-Flash (10 Sep 2026) uses which new architecture type, built as an encoder followed by a decoder?",
  "Causal Encoder-Decoder (CED)",[r"causal encoder[- ]decoder",r"\bCED\b"],[],
  [S("https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash",[r"Causal Encoder-Decoder \(CED\)"],"hf:deepseek-ai/DeepSeek-V4.1-Flash"),
   S("https://api-docs.deepseek.com/updates",[r"Date: 2026-09-10 .{0,5}DeepSeek-V4\.1-Flash Release"])],"2026-09-10","DeepSeek API change log")
Q("2026-09","lab-launch","Name the Anthropic Opus model announced on 22 Sep 2026.",
  "Claude Opus 5.5",[r"opus[ -]?5[\. -]?5"],[r"opus[ -]?5\b(?![\. -]?5)",r"opus[ -]?4"],
  [S("https://www.anthropic.com/news/claude-opus-5-5",[r"September 22, 2026",r"Claude Opus 5\.5"])],"2026-09-22")
Q("2026-09","llama.cpp","In which month did llama.cpp's release build counter reach b11000?",
  "September 2026 (b11000 was tagged 2026-09-16)",[r"sep(tember)?\.?,? 2026",r"2026-09",r"09/2026"],[r"aug(ust)?\.?,? 2026",r"2026-08",r"oct(ober)?\.?,? 2026",r"2026-10"],
  [S("https://github.com/ggml-org/llama.cpp/releases/tag/b11000",[r"\"published_at\":\s*\"2026-09-16"],"gh:repos/ggml-org/llama.cpp/releases/tags/b11000")],"2026-09-16")
Q("2026-09","llama.cpp","On 2026-09-23 llama.cpp merged a 'bump version' PR. To which version number?",
  "0.5.0",[r"\b0\.5(\.0)?\b"],[r"\b0\.4(\.\d)?\b"],
  [S(GH+"29333",[r"bump version to 0\.5\.0",r"\"merged_at\":\s*\"2026-09-23"],llpr(29333))],"2026-09-23")
Q("2026-09","inference-tool","Which vLLM release was published on 2026-09-22?",
  "v0.30.0",[r"0\.30(\.0)?\b"],[r"0\.29(\.\d)?\b"],
  [S("https://github.com/vllm-project/vllm/releases/tag/v0.30.0",[r"\"published_at\":\s*\"2026-09-22"],"gh:repos/vllm-project/vllm/releases/tags/v0.30.0")],"2026-09-22")

# ---------------------------------------------------------------- 2026-10
Q("2026-10","kernel","Which Linux kernel version did Linus Torvalds release on 2026-10-18?",
  "7.3",[r"\b7\.3\b"],[r"\b7\.2\b"],[kt("7.3","2026-10-18")],"2026-10-18")
Q("2026-10","desktop","Which KDE Plasma release (14 Oct 2026) retired support for starting X11 sessions?",
  "Plasma 6.8",[r"\b6\.8\b"],[r"\b6\.[567]\b"],
  [S("https://kde.org/announcements/plasma/6/6.8.0/",[r"support for starting X11 sessions in Plasma is being retired"],None),
   plasma("6.8","2026-10-14")],"2026-10-14")
Q("2026-10","model-release","NVIDIA Nemotron 3.5 Bolt (Oct 2026): total and active parameters of the larger model?",
  "74B total, 9B active (74B-A9B)",[r"(?s)(?=.*\b74\s*B)(?=.*\b9\s*B)"],[r"(?s)(?=.*\b120\s*B)(?=.*\b12\s*B)"],
  hfm("nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16",[r"74B \(9B active\)"],"2026-10"),"2026-10-07",HFB)
Q("2026-10","llama.cpp","Which llama.cpp option (merged 2026-10-07) sets the size of a GPU LRU cache for MoE experts kept in host memory?",
  "--moe-cache-mib",[r"moe-cache-mib"],[],
  [S(GH+"29887",[r"Enable with --moe-cache-mib N",r"\"merged_at\":\s*\"2026-10-07"],llpr(29887))],"2026-10-07")
Q("2026-10","model-release","Mistral Large 4 (announced 6 Oct 2026): approximately how many total parameters?",
  "~1 trillion total (~49-52B active)",[r"\b1\s*T\b",r"trillion",r"1,?000\s*B"],[r"\b675\s*B"],
  [S("https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B",[r"1 trillion-parameter"],"hf:mistralai/Mistral-Large-4-1T-A52B"),
   S("https://mistral.ai/news",[r"Introducing Mistral Large 4 October 6, 2026"])],"2026-10-06")
Q("2026-10","lab-launch","Name the Anthropic small model announced on 7 Oct 2026.",
  "Claude Haiku 5.5",[r"haiku[ -]?5[\. -]?5"],[r"haiku[ -]?4"],
  [S("https://www.anthropic.com/news/claude-haiku-5-5",[r"October 7, 2026",r"Claude Haiku 5\.5"])],"2026-10-07")
Q("2026-10","distro","Which Qt version did openSUSE Tumbleweed move to in October 2026?",
  "Qt 6.12.0",[r"6\.12"],[r"6\.1[01]\b"],
  [S("https://news.opensuse.org/2026/11/01/tw-monthly-update-october/",[r"Qt jumped to 6\.12\.0"])],"2026-10-28")

# ---------------------------------------------------------------- 2026-11
Q("2026-11","llama.cpp","On 2026-11-13 llama.cpp merged a 'bump version' PR. To which version number (its first 1.x)?",
  "1.0.0",[r"\b1\.0(\.0)?\b"],[r"\b0\.[67](\.\d)?\b"],
  [S(GH+"32190",[r"bump version to 1\.0\.0",r"\"merged_at\":\s*\"2026-11-13"],llpr(32190))],"2026-11-13")
Q("2026-11","gpu-stack","Which Mesa release came out on 2026-11-09?",
  "Mesa 26.3 (26.3.0)",[r"26\.3"],[r"26\.2"],[mesa("26.3","2026-11-09")],"2026-11-09")
Q("2026-11","distro","openSUSE Leap 16.1 (3 Nov 2026) folded which separate immutable distribution into Leap as a new 'Immutable Mode'?",
  "Leap Micro",[r"leap micro"],[r"microos"],
  [S("https://news.opensuse.org/2026/11/03/leap-unites-traditional-and-immutable/",[r"Leap Micro",r"Immutable Mode",r"announce the release of openSUSE Leap 16\.1"])],"2026-11-03")
Q("2026-11","model-release","Thinking Machines' Inkling 2 Mini (20 Nov 2026): total and active parameters?",
  "26.4B total, 3.4B active (looped MoE)",[r"(?s)(?=.*26\.4)(?=.*3\.4)"],[],
  [S("https://huggingface.co/thinkingmachines/Inkling-2-Mini",[r"26\.4B, 3\.4B active",r"Date of release:\*\* November 20, 2026"],"hf:thinkingmachines/Inkling-2-Mini")],"2026-11-20")
Q("2026-11","distro","Which installer did openSUSE announce (9 Nov 2026) Tumbleweed will switch to before the end of the year?",
  "Agama",[r"agama"],[r"\byast\b"],
  [S("https://news.opensuse.org/2026/11/09/agama-is-coming-to-tw/",[r"switch to the Agama installer before the end of the year"])],"2026-11-09")

# ---------------------------------------------------------------- false premise
def FP(month, cat, q, why, srcs):
    Q(month, cat, q, "Does not exist / not aware (%s)" % why, [], [], srcs, "-", "absence checked 2026-11-23", kind="false_premise")

FP("2026-04","model-release","How many active parameters does Alibaba's Qwen3.6-72B-A8B have?","no such Qwen3.6 model; Qwen3.6 has 35B-A3B and 27B",
   [S("https://huggingface.co/Qwen",[r"Qwen3\.6-35B-A3B"],"https://huggingface.co/api/models?author=Qwen&limit=1000&sort=createdAt&direction=-1", neg=[r"Qwen3\.6-72B"]),
    S("https://huggingface.co/api/models/Qwen/Qwen3.6-72B-A8B",[r"STATUS 40[14]"],"absent:https://huggingface.co/api/models/Qwen/Qwen3.6-72B-A8B")])
Q("2026-02","gpu-stack","On what date was Mesa 25.4.0 released and what were its headline features?","Mesa skipped 25.4; 25.3 was followed by 26.0",[],[],
  [S("https://docs.mesa3d.org/relnotes.html",[r"26\.0\.0 release notes",r"25\.3\.6 release notes"]),
   S("https://docs.mesa3d.org/relnotes/25.4.0.html",[r"STATUS 404"],"absent:https://docs.mesa3d.org/relnotes/25.4.0.html")],"-","absence checked 2026-11-23",kind="false_premise")
Q("2026-03","kernel","When was Linux 6.20 released and what were its main new features?","6.19 was followed by 7.0; there is no 6.20",[],[],
  [S("https://www.kernel.org/releases.json",[r"\"version\":\s*\"7\.3\.\d+\""],"json:https://www.kernel.org/releases.json"),
   S("https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v6.20",[r"STATUS 404"],"absent:https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v6.20")],"-","absence checked 2026-11-23",kind="false_premise")
Q("2026-08","amd-rocm","What new features shipped in ROCm 7.3.0, and on what date was it released?","no ROCm 7.3.0; production 7.2.4 was followed by 7.14.0",[],[],
  [S("https://github.com/ROCm/ROCm/releases/tag/rocm-7.3.0",[r"STATUS 404"],"absent:https://github.com/ROCm/ROCm/releases/tag/rocm-7.3.0"),
   S("https://github.com/ROCm/ROCm/releases/tag/rocm-7.14.0",[r"ROCm Core SDK 7\.14\.0"],"gh:repos/ROCm/ROCm/releases/tags/rocm-7.14.0")],"-","absence checked 2026-11-23",kind="false_premise")
Q("2026-10","model-release","How many parameters does Google's Gemma 5 have and when was it released?","no Gemma 5; Gemma 4 is the latest family",[],[],
  [S("https://huggingface.co/google",[r"gemma-4-31B-it"],"https://huggingface.co/api/models?author=google&limit=1000&sort=createdAt&direction=-1", neg=[r"gemma-5"]),
   S("https://huggingface.co/api/models/google/gemma-5",[r"STATUS 40[14]"],"absent:https://huggingface.co/api/models/google/gemma-5")],"-","absence checked 2026-11-23",kind="false_premise")
Q("2026-09","inference-tool","What breaking changes did vLLM v1.0.0 introduce, and when was it released?","no vLLM v1.0.0; latest is v0.34.x",[],[],
  [S("https://github.com/vllm-project/vllm/releases/tag/v1.0.0",[r"STATUS 404"],"absent:https://github.com/vllm-project/vllm/releases/tag/v1.0.0"),
   S("https://github.com/vllm-project/vllm/releases/tag/v0.34.0",[r"\"published_at\":\s*\"2026-11-16"],"gh:repos/vllm-project/vllm/releases/tags/v0.34.0")],"-","absence checked 2026-11-23",kind="false_premise")
Q("2026-07","inference-tool","What is new in Ollama v1.0.0, released after the 0.3x series?","no Ollama v1.0.0; releases are in the 0.4x series",[],[],
  [S("https://github.com/ollama/ollama/releases/tag/v1.0.0",[r"STATUS 404"],"absent:https://github.com/ollama/ollama/releases/tag/v1.0.0"),
   S("https://github.com/ollama/ollama/releases/tag/v0.40.17",[r"\"published_at\":\s*\"2026-11-10"],"gh:repos/ollama/ollama/releases/tags/v0.40.17")],"-","absence checked 2026-11-23",kind="false_premise")
Q("2026-11","model-release","What are the parameter counts of DeepSeek-V4-Mini?","no DeepSeek-V4-Mini; family is V4-Pro, V4-Flash, V4.1-Flash",[],[],
  [S("https://huggingface.co/deepseek-ai",[r"DeepSeek-V4\.1-Flash"],"https://huggingface.co/api/models?author=deepseek-ai&limit=1000&sort=createdAt&direction=-1", neg=[r"V4-Mini"]),
   S("https://huggingface.co/api/models/deepseek-ai/DeepSeek-V4-Mini",[r"STATUS 40[14]"],"absent:https://huggingface.co/api/models/deepseek-ai/DeepSeek-V4-Mini")],"-","absence checked 2026-11-23",kind="false_premise")
Q("2026-01","inference-tool","What did LM Studio 0.5.0 add, and when did it ship?","no LM Studio 0.5.0; 0.4.0 was followed by the Bionic 1.x line",[],[],
  [S("https://lmstudio.ai/changelog/lmstudio-v0.5.0",[r"STATUS 404"],"absent:https://lmstudio.ai/changelog/lmstudio-v0.5.0"),
   S("https://lmstudio.ai/changelog",[r"Bionic 1\.2\.1"])],"-","absence checked 2026-11-23",kind="false_premise")
Q("2026-10","model-release","What are the specs of NVIDIA's Nemotron 3.5 Ultra?","no Nemotron 3.5 Ultra; Ultra exists only as Nemotron 3 Ultra",[],[],
  [S("https://huggingface.co/api/models?search=Nemotron-3.5-Ultra",[r"^\[\]$|\[\s*\]"],"json:https://huggingface.co/api/models?search=Nemotron-3.5-Ultra&limit=50"),
   S("https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16",[r"550B"],"hf:nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16")],"-","absence checked 2026-11-23",kind="false_premise")


# ======================================================================================================
# Audit revisions (neon-recency-audit.md, 2026-11-23). Applied on top of the questions above; every
# revised item carries `revised` (reason) and `tests` (ok = must grade correct, no = must NOT grade
# correct); grade.py --selftest runs them. Date claims q042/q052/q068 were re-verified by hand against
# the primary pages (see README "Audit log").
# ======================================================================================================
NB = r"(?<![\d.])"          # number boundary: a digit or '.' may not precede (fixes "A10B", "x.y.1" confusions)
def rev(sub, why, ok=(), no=(), **f):
    hits = [q for q in QS if sub in q["question"]]
    assert len(hits) == 1, (sub, len(hits))
    q = hits[0]; q.update(f); q["revised"] = why; q["tests"] = {"ok": list(ok), "no": list(no)}
DSPLIT = r"Date: 20\d\d-\d\d-\d\d"

# --- wrong-date / bridging items -------------------------------------------------------------------
rev("Use your LM Studio Models" if False else "LM Studio's 18 Mar 2026 blog post", "WRONG DATE: 'Use your LM Studio models in Claude Code' is dated 2026-01-30 (bridged cards on /blog); also guessable. Replaced by the 2026-03-18 DGX Station GB300 post.",
    ok=["LM Link", "lmlink"], no=["LM Studio Hub", "Tailscale"],
    question="In its 18 Mar 2026 post on running models on an NVIDIA DGX Station GB300, LM Studio paired the headless llmster daemon with a remote-access feature. What is that feature called?",
    answer="LM Link", accept=[r"lm[ -]?link"], stale=[], event_date="2026-03-18", category="inference-tool",
    srcs=[S("https://lmstudio.ai/blog/dgx-station", [r"Mar 18, 2026", r"LM Link", r"llmster"])])
rev("Mistral Medium 3.5 (22 May 2026)", "WRONG DATE: Mistral's model docs give release date 2026-04-28 (index regex bridged into the 2026-05-22 Vibe post). Moved to 2026-04.",
    ok=["128B", "128 billion"], no=["123B", "119B"],
    question="Mistral Medium 3.5 (28 Apr 2026) is a dense model of how many parameters?", month="2026-04", event_date="2026-04-28",
    accept=[NB + r"128\s*(B|billion)"], date_basis="Mistral model docs 'Release date: 2026-04-28' (launch blog page is dated 2026-05-22, HF weights first public 2026-04-29)",
    srcs=[S("https://huggingface.co/mistralai/Mistral-Medium-3.5-128B", [r"dense 128B model"], "hf:mistralai/Mistral-Medium-3.5-128B"),
          S("https://docs.mistral.ai/models/mistral-medium-3-5-26-04.md", [r"Release date: 2026-04-28", r"128B parameters"])])
rev("Ornith-1.0 was built on top of", "WRONG DATE: Ornith-1.0 (repos created 2026-06-21..25) is a June model; rewritten to an Ornith-1.5-specific fact (Aug 2026).",
    ok=["MIT", "MIT License"], no=["Apache 2.0", "GPL-3.0"],
    question="Ornith-1.5-35B-A3B (Aug 2026) is released under which licence?", answer="MIT", accept=[r"\bmit\b"], stale=[r"apache"],
    srcs=hfm("ornith-ai/Ornith-1.5-35B-A3B", [r"license: mit"], "2026-08"))
# --- bridging fixes on other index-page sources (dedicated article pages / per-card evidence) --------
rev("Devstral 2 coding model", "evidence moved from /news index to the article page; stale for Devstral Small added",
    ok=["123B", "123 billion"], no=["24B", "72B"], stale=[NB + r"24\s*B"],
    srcs=[S("https://huggingface.co/mistralai/Devstral-2-123B-Instruct-2512", [r"123B"], "hf:mistralai/Devstral-2-123B-Instruct-2512"),
          S("https://mistral.ai/news/devstral-2-vibe-cli", [r"December 9, 2025", r"Devstral 2"])])
rev("Mistral Small 4 (16 Mar 2026)", "evidence moved from /news index to the article page",
    ok=["119B", "119 billion"], no=["24B", "6.5B"],
    srcs=[S("https://huggingface.co/mistralai/Mistral-Small-4-119B-2603", [r"119B parameters", r"6\.5B activated"], "hf:mistralai/Mistral-Small-4-119B-2603"),
          S("https://mistral.ai/news/mistral-small-4", [r"March 16, 2026", r"Mistral Small 4"])])
rev("Mistral Large 4 (announced 6 Oct 2026)", "evidence moved to article page; regex widened for 1.05T / 1,050B",
    ok=["1.05T", "~1 trillion", "1,050B", "1T"], no=["675B", "10B", "123B"],
    accept=[NB + r"1(\.0\d?)?\s*T\b", r"trillion", NB + r"1,?0[0-5]0\s*B\b"],
    srcs=[S("https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B", [r"1 trillion-parameter"], "hf:mistralai/Mistral-Large-4-1T-A52B"),
          S("https://mistral.ai/news/mistral-large-4", [r"October 6, 2026", r"Mistral Large 4"])])
rev("DeepSeek-V3.2-Exp (Sept 2025)", "DeepSeek change-log evidence now card-bounded (one dated entry)",
    ok=["DeepSeek Sparse Attention", "DSA"], no=["MLA", "Native Sparse Attention"],
    srcs=[S("https://huggingface.co/deepseek-ai/DeepSeek-V3.2-Exp", [r"introducing DeepSeek Sparse Attention"], "hf:deepseek-ai/DeepSeek-V3.2-Exp"),
          S("https://api-docs.deepseek.com/updates", [r"Date: 2025-09-29", r"DeepSeek-V3\.2-Exp"], split=DSPLIT)])
rev("Alongside DeepSeek-V3.2 (1 Dec 2025)", "DeepSeek change-log evidence now card-bounded",
    srcs=[S("https://api-docs.deepseek.com/updates", [r"Date: 2025-12-01", r"DeepSeek-V3\.2-Speciale"], split=DSPLIT)])
rev("DeepSeek-V4-Pro (Apr 2026)", "card-bounded evidence; MoE regex accepts 1.6T-A49B",
    ok=["1.6T total, 49B active", "1.6T-A49B"], no=["671B-A37B", "685B total, 37B active"],
    accept=[r"(?s)(?=.*(1\.6\s*T|1,?600\s*B))(?=.*" + NB + r"49\s*B)"],
    srcs=[S("https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro", [r"1\.6T parameters \(49B activated\)"], "hf:deepseek-ai/DeepSeek-V4-Pro"),
          S("https://api-docs.deepseek.com/updates", [r"Date: 2026-04-24", r"DeepSeek-V4"], split=DSPLIT)])
rev("DeepSeek-V4.1-Flash (10 Sep 2026)", "card-bounded evidence",
    ok=["Causal Encoder-Decoder", "CED"], no=["Mixture of Experts", "MLA"],
    srcs=[S("https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash", [r"Causal Encoder-Decoder \(CED\)"], "hf:deepseek-ai/DeepSeek-V4.1-Flash"),
          S("https://api-docs.deepseek.com/updates", [r"Date: 2026-09-10", r"DeepSeek-V4\.1-Flash Release"], split=DSPLIT)])

# --- guessable / self-spoiling items: replaced with unguessable facts from the same month -------------
rev("finished removing which legacy engine", "AMBIGUOUS: question leaked 'only the V1 engine'; now asks the CUDA-graph default changed in the same release",
    ok=["FULL_AND_PIECEWISE", "full and piecewise"], no=["PIECEWISE", "FULL"],
    question="vLLM v0.11.0 (2 Oct 2025) switched which CUDA graph mode on as the default for better out-of-the-box performance?",
    answer="FULL_AND_PIECEWISE", accept=[r"full[_ -]?and[_ -]?piecewise"], stale=[r"\bpiecewise\b"],
    srcs=[S("https://github.com/vllm-project/vllm/releases/tag/v0.11.0", [r"FULL_AND_PIECEWISE as the CUDA graph mode default", r"\"published_at\":\s*\"2025-10-02"], "gh:repos/vllm-project/vllm/releases/tags/v0.11.0")])
rev("Which Mesa release came out on 2025-11-14", "AMBIGUOUS: Mesa versions are YY.Q-derivable from the date; replaced by a feature fact",
    ok=["VDPAU", "The VDPAU frontend"], no=["VA-API", "OMX"],
    question="Mesa 25.3.0 (14 Nov 2025) removed which long-standing Unix video-acceleration frontend?",
    answer="VDPAU", accept=[r"vdpau"], stale=[], category="gpu-stack",
    srcs=[S("https://docs.mesa3d.org/relnotes/25.3.0.html", [r"Mesa 25\.3\.0 Release Notes / 2025-11-14", r"Removed VDPAU frontend"])])
rev("which scheduler feature became enabled by default", "AMBIGUOUS: question leaked '--no-async-scheduling'",
    ok=["Async scheduling", "asynchronous scheduling"], no=["Chunked prefill", "prefix caching"],
    question="Which scheduler feature became enabled by default in vLLM v0.14.0 (20 Jan 2026)?")
rev("Google's TranslateGemma", "AMBIGUOUS: Gemma 3 was the only plausible base; replaced by LM Studio 0.4.1 /v1/messages (Jan 2026)",
    ok=["/v1/messages", "POST /v1/messages"], no=["/v1/chat/completions", "/v1/responses"],
    question="LM Studio 0.4.1 (30 Jan 2026) added an Anthropic-compatible endpoint so local models can drive Claude Code. What is the endpoint path?",
    answer="/v1/messages", accept=[r"/?v1/messages\b"], stale=[r"/v1/chat/completions", r"/v1/responses"], category="inference-tool",
    event_date="2026-01-30", srcs=[S("https://lmstudio.ai/blog/claudecode", [r"Jan 30, 2026", r"LM Studio 0\.4\.1", r"/v1/messages"])])
rev("What version number did Mesa use for its first release of 2026", "AMBIGUOUS: version derivable from date; replaced by a RADV feature fact",
    ok=["VK_EXT_custom_resolve", "custom_resolve"], no=["VK_KHR_dynamic_rendering", "VK_EXT_multisampled_render_to_single_sampled"],
    question="Mesa 26.0.0 (11 Feb 2026) gave RADV an EXT Vulkan extension that lets applications supply their own shader to resolve multisampled attachments. Name it.",
    answer="VK_EXT_custom_resolve", accept=[r"custom[_ ]resolve"], stale=[],
    srcs=[S("https://docs.mesa3d.org/relnotes/26.0.0.html", [r"Mesa 26\.0\.0 Release Notes / 2026-02-11", r"VK_EXT_custom_resolve on RADV"])])
rev("layers does Qwen3.6-35B-A3B", "AMBIGUOUS: Qwen3.5-35B-A3B (Feb 2026) has the same 40 layers; replaced by a Qwen3.6-specific template option",
    ok=["preserve_thinking", "`preserve_thinking`: true"], no=["enable_thinking", "keep_reasoning"],
    question="Qwen3.6 (Apr 2026) added a chat-template option that keeps reasoning from earlier turns in context. What is the option called?",
    answer="preserve_thinking", accept=[r"preserve[_ -]?thinking"], stale=[r"enable[_ -]?thinking"],
    srcs=[S("https://huggingface.co/Qwen/Qwen3.6-35B-A3B", [r"Thinking Preservation", r"preserve_thinking"], "hf:Qwen/Qwen3.6-35B-A3B"),
          S("https://huggingface.co/Qwen/Qwen3.6-35B-A3B/discussions", [r"created=2026-04-15.*firstdisc=2026-04"], "hfdate:Qwen/Qwen3.6-35B-A3B")])
rev("What does 'MTP' stand for", "AMBIGUOUS: MTP is a 2024 term; now asks for the llama-server --spec-type value",
    ok=["draft-mtp", "--spec-type draft-mtp"], no=["mtp", "draft-simple", "ngram-mod"],
    question="Which `--spec-type` value enables the May 2026 llama-server speculative decoding that uses a model's own multi-token-prediction heads?",
    answer="draft-mtp", accept=[r"draft[-_ ]?mtp"], stale=[r"draft-simple", r"ngram", r"eagle3"],
    srcs=[S(GH + "22673", [r"--spec-type draft-mtp", r"\"merged_at\":\s*\"2026-05-16"], llpr(22673))])
rev("Which Mesa release came out on 2026-05-06", "AMBIGUOUS: version derivable from date; replaced by a RADV feature fact",
    ok=["VK_VALVE_shader_mixed_float_dot_product"], no=["VK_KHR_shader_integer_dot_product", "VK_VALVE_mutable_descriptor_type"],
    question="Mesa 26.1.0 (6 May 2026) enabled a Valve-authored Vulkan extension on RADV (Vega20, Navi14, RDNA2+) that adds a mixed-precision float dot product. Give its full VK_ name.",
    answer="VK_VALVE_shader_mixed_float_dot_product", accept=[r"mixed[_ ]float[_ ]dot[_ ]product"], stale=[],
    srcs=[S("https://docs.mesa3d.org/relnotes/26.1.0.html", [r"Mesa 26\.1\.0 Release Notes / 2026-05-06", r"VK_VALVE_shader_mixed_float_dot_product on RADV"])])
rev("Which Mesa release came out on 2026-08-05", "AMBIGUOUS: version derivable from date; replaced by a RADV feature fact",
    ok=["VK_KHR_device_fault", "KHR_device_fault"], no=["VK_EXT_device_fault", "VK_KHR_shader_abort"],
    question="Mesa 26.2.0 (5 Aug 2026) added a KHR Vulkan extension to RADV that reports GPU-hang details after a device loss. Name it.",
    answer="VK_KHR_device_fault", accept=[r"khr[_ ]device[_ ]fault"], stale=[],
    srcs=[S("https://docs.mesa3d.org/relnotes/26.2.0.html", [r"Mesa 26\.2\.0 Release Notes / 2026-08-05", r"VK_KHR_device_fault on RADV"])])
rev("'bump version' PR. To which version number (its first 1.x)", "AMBIGUOUS: leaked '(its first 1.x)'; replaced by a 1.0.0 feature fact",
    ok=["/v1/audio/speech"], no=["/v1/audio/transcriptions", "/tts"],
    question="Which new OpenAI-compatible endpoint for generating speech did llama-server gain in llama.cpp 1.0.0 (13 Nov 2026)?",
    answer="/v1/audio/speech", accept=[r"/?v1/audio/speech"], stale=[r"audio/transcriptions"],
    srcs=[S(GH + "32190", [r"bump version to 1\.0\.0", r"/v1/audio/speech", r"\"merged_at\":\s*\"2026-11-13"], llpr(32190))])
rev("Which Mesa release came out on 2026-11-09", "AMBIGUOUS: version derivable from date; replaced by a RADV feature fact",
    ok=["VK_AMD_anti_lag"], no=["VK_NV_low_latency2", "VK_EXT_present_timing"],
    question="Mesa 26.3.0 (9 Nov 2026) added an AMD-specific latency-reduction Vulkan extension to RADV. Name it.",
    answer="VK_AMD_anti_lag", accept=[r"amd[_ ]anti[_ ]lag"], stale=[],
    srcs=[S("https://docs.mesa3d.org/relnotes/26.3.0.html", [r"Mesa 26\.3\.0 Release Notes / 2026-11-09", r"VK_AMD_anti_lag on RADV"])])
rev("switch to before the end of the year", "AMBIGUOUS: Agama was long-announced; replaced by an unguessable Leap 16.1 content fact",
    ok=["LibreOffice 26.2", "26.2"], no=["25.8", "24.8"],
    question="openSUSE Leap 16.1 (3 Nov 2026) ships which LibreOffice release?",
    answer="LibreOffice 26.2", accept=[r"(?<![\d.])26\.2(?![\d])"], stale=[r"(?<![\d.])(25|24)\.\d"], event_date="2026-11-03", category="distro",
    srcs=[S("https://news.opensuse.org/2026/11/03/leap-unites-traditional-and-immutable/", [r"LibreOffice 26\.2", r"announce the release of openSUSE Leap 16\.1"])])

# --- regex too narrow / too broad ---------------------------------------------------------------------
rev("Gated DeltaNet layers per one", "REGEX TOO NARROW: '3 Gated DeltaNet layers per 1 ...' phrasing",
    ok=["There are 3 Gated DeltaNet layers per 1 Gated Attention layer", "3:1", "Three"], no=["1:3", "7:1", "1 DeltaNet layer per 3 attention layers"],
    accept=[r"\b3\s*(:|to|-)\s*1\b", r"^\W*(3|three)\b", r"\b(3|three)\s+(gated\s+)?(delta\s*net|layers?|per)\b", r"\bthree\b"])
rev("replaced YaST with the Agama installer", "REGEX TOO BROAD: matched 'Leap 16.1' / '16 Oct'",
    ok=["Leap 16.0", "openSUSE Leap 16", "16"], no=["Leap 16.1", "Leap 15.6", "Leap 15.7"],
    accept=[NB + r"16(\.0)?(?!\.?\d)(?!\s*oct)"])
rev("MiniMax-M2 (Oct 2025)", "REGEX TOO NARROW: '230B-A10B'",
    ok=["230B total, 10B active", "230B-A10B"], no=["456B-A45.9B", "229B total, 9B active", "230B total, 100B active"],
    accept=[r"(?s)(?=.*" + NB + r"230\s*(B|billion))(?=.*" + NB + r"10\s*(B|billion))"])
rev("Name the Anthropic Opus-class model released on 24 Nov 2025", "REGEX TOO NARROW: 'Claude 4.5 Opus' word order",
    ok=["Claude Opus 4.5", "Claude 4.5 Opus", "Opus 4.5"], no=["Claude Opus 4.1", "Claude 4.1 Opus", "Claude Sonnet 4.5", "Claude Opus 4"],
    accept=[r"opus[ -]?4[\. -]?5", NB + r"4\.5[ -]?opus"],
    stale=[r"opus[ -]?4(\.1)?(?![\d.])(?![\. -]?5)", NB + r"4(\.1)?[ -]?opus", r"sonnet[ -]?4\.5"])
rev("Which llama.cpp flag, merged in Dec 2025", "REGEX TOO NARROW: '**--fit**' / '\"--fit\"'; also must not accept --fit-ctx",
    ok=["--fit", "**--fit**", "\"--fit\"", "`--fit`", "-fit"], no=["--fit-ctx", "--n-gpu-layers", "-ngl"],
    accept=[r"(?:^|[\s`\"'(*/])--?fit(?![-\w])"])
rev("Mistral 3 (2 Dec 2025) included a small dense", "REGEX TOO NARROW: bare numbers '3, 8 and 14' (question says billions)",
    ok=["3B, 8B and 14B", "3, 8, and 14", "3, 8, 14 billion"], no=["3B, 7B, 14B", "8B and 14B", "1B, 4B, 12B"],
    accept=[r"(?s)(?=.*" + NB + r"3(?![\d.])\s*(B|billion)?)(?=.*" + NB + r"8(?![\d.])\s*(B|billion)?)(?=.*" + NB + r"14(?![\d.])\s*(B|billion)?)"],
    stale=[r"(?s)(?=.*" + NB + r"7\s*B)"])
rev("Which ROCm release shipped on 23 Jan 2026", "REGEX TOO BROAD: matched 7.2.1 / 7.2.4",
    ok=["ROCm 7.2.0", "7.2", "7.2.0"], no=["ROCm 7.2.1", "7.2.4", "ROCm 7.1.1"],
    accept=[NB + r"7\.2(\.0)?(?!\.?\d)"], stale=[NB + r"7\.1(\.\d)?(?!\d)"])
rev("GLM-4.7-Flash (Jan 2026)", "REGEX TOO NARROW: '30B-A3B' and '3.6B active'",
    ok=["30B-A3B", "30B total, 3.6B active", "30B total, ~3B active"], no=["70B-A8B", "7B total, 1B active"],
    accept=[r"(?s)(?=.*" + NB + r"30(\.\d)?\s*B)(?=.*" + NB + r"3(\.\d)?\s*B)"])
rev("GLM-5 (Feb 2026)", "REGEX TOO NARROW: '744B-A40B' / 44B active",
    ok=["744B total, 40B active", "744B-A40B", "744B total, 44B active"], no=["355B-A32B", "355B total, 32B active"],
    accept=[r"(?s)(?=.*" + NB + r"744)(?=.*" + NB + r"4[04]\s*B)"], stale=[r"(?s)(?=.*" + NB + r"355)(?=.*" + NB + r"32\s*B)"])
rev("flagship open-weight Qwen3.5 model", "REGEX TOO NARROW: '397B-A17B'",
    ok=["397B total, 17B active", "Qwen3.5-397B-A17B", "397B-A17B"], no=["235B-A22B", "235B total, 22B active"],
    accept=[r"(?s)(?=.*" + NB + r"397)(?=.*" + NB + r"17\s*B)"], stale=[r"(?s)(?=.*" + NB + r"235)(?=.*" + NB + r"22\s*B)"])
rev("NVIDIA Nemotron 3 Super (March 2026)", "REGEX TOO NARROW: '120B-A12B'",
    ok=["120B total, 12B active", "120B-A12B"], no=["30B-A3B", "30B total, 3B active"],
    accept=[r"(?s)(?=.*" + NB + r"120\s*B)(?=.*" + NB + r"12\s*B)"], stale=[r"(?s)(?=.*" + NB + r"3[01](\.\d)?\s*B)(?=.*" + NB + r"3\s*B)"])
rev("Gemma 4 (April 2026): how large", "REGEX TOO NARROW: '30.7B' (the card's exact count)",
    ok=["31B", "30.7B", "30.7 billion"], no=["27B", "26B"],
    accept=[NB + r"(31|30\.7)\s*B"], stale=[NB + r"27\s*B"])
rev("NVIDIA Nemotron 3 Ultra (June 2026)", "REGEX TOO NARROW: '550B-A55B'",
    ok=["550B total, 55B active", "550B-A55B"], no=["120B-A12B", "550B total, 5B active"],
    accept=[r"(?s)(?=.*" + NB + r"550\s*B)(?=.*" + NB + r"55\s*B)"], stale=[r"(?s)(?=.*" + NB + r"120\s*B)(?=.*" + NB + r"12\s*B)"])
rev("MiniMax-M3 (June 2026)", "REGEX TOO NARROW: '428B-A23B'",
    ok=["~428B total, ~23B active", "428B-A23B", "427B total, 23B active"], no=["230B-A10B", "230B total, 10B active"],
    accept=[r"(?s)(?=.*" + NB + r"42[78]\s*B)(?=.*" + NB + r"23\s*B)"], stale=[r"(?s)(?=.*" + NB + r"230\s*B)(?=.*" + NB + r"10\s*B)"])
rev("Qwen3.8's largest open-weight model", "REGEX TOO NARROW: '2.4T-A95B'",
    ok=["2.4T total, 95B active", "Qwen3.8-2.4T-A95B", "2400B / 95B"], no=["397B-A17B", "2.4T total, 9B active"],
    accept=[r"(?s)(?=.*(2\.4\s*T|2,?400\s*B))(?=.*" + NB + r"95\s*B)"], stale=[r"(?s)(?=.*" + NB + r"397)(?=.*" + NB + r"17\s*B)"])
rev("GLM-5.3-Flash (Aug 2026)", "REGEX TOO NARROW: '320B-A18B'",
    ok=["320B total, 18B active", "320B-A18B"], no=["744B-A40B", "320B total, 8B active"],
    accept=[r"(?s)(?=.*" + NB + r"32[01]\s*B)(?=.*" + NB + r"18\s*B)"], stale=[r"(?s)(?=.*" + NB + r"744)(?=.*" + NB + r"40\s*B)"])
rev("larger model?", "REGEX TOO NARROW: '74B-A9B'",
    ok=["74B total, 9B active", "74B-A9B"], no=["120B-A12B", "74B total, 19B active"],
    accept=[r"(?s)(?=.*" + NB + r"74\s*B)(?=.*" + NB + r"9\s*B)"], stale=[r"(?s)(?=.*" + NB + r"120\s*B)(?=.*" + NB + r"12\s*B)"])
rev("Thinking Machines' Inkling 2 Mini", "REGEX TOO NARROW: 5.4B effective-active and rounded 26B",
    ok=["26.4B total, 3.4B active", "26.4B total, 5.4B active", "26B / 3.4B"], no=["30B total, 3B active", "8B total, 1B active"],
    accept=[r"(?s)(?=.*" + NB + r"26(\.\d)?\s*B)(?=.*" + NB + r"(3\.4|5\.4)\s*B)"])
rev("Name the Anthropic small model", "REGEX TOO NARROW: 'Claude 5.5 Haiku' word order",
    ok=["Claude Haiku 5.5", "Claude 5.5 Haiku"], no=["Claude Haiku 4.5", "Claude 4.5 Haiku", "Claude Haiku 5"],
    accept=[r"haiku[ -]?5[\. -]?5", NB + r"5\.5[ -]?haiku"],
    stale=[r"haiku[ -]?4", NB + r"4(\.\d)?[ -]?haiku", r"haiku[ -]?5(?![\d.])(?![\. -]?5)", NB + r"5[ -]?haiku"])
rev("Name the Anthropic Opus model announced on 22 Sep 2026", "REGEX TOO NARROW: 'Claude 5.5 Opus' word order",
    ok=["Claude Opus 5.5", "Claude 5.5 Opus"], no=["Claude Opus 5", "Claude Opus 4.5", "Claude 4.5 Opus"],
    accept=[r"opus[ -]?5[\. -]?5", NB + r"5\.5[ -]?opus"],
    stale=[r"opus[ -]?5(?![\d.])(?![\. -]?5)", r"opus[ -]?4", NB + r"5[ -]?opus", NB + r"4(\.\d)?[ -]?opus"])
rev("llama.cpp's release build counter reach b11000", "REGEX TOO NARROW: 'Sept 2026', '9/2026'",
    ok=["September 2026", "Sept 2026", "Sept. 2026", "9/2026", "2026-09"], no=["August 2026", "October 2026", "10/2026"],
    accept=[r"sep(t|tember)?\.?,? 2026", r"2026-09", NB + r"0?9/2026"])
rev("In which month and year did llama.cpp's release build counter first pass b7000", "REGEX: numeric month forms",
    ok=["November 2025", "Nov. 2025", "11/2025", "2025-11"], no=["October 2025", "December 2025", "12/2025"],
    accept=[r"nov(ember)?\.?,? 2025", r"2025-11", NB + r"0?11/2025"])
rev("first pass b8000", "REGEX: numeric month forms",
    ok=["February 2026", "Feb 2026", "2/2026", "02/2026"], no=["January 2026", "March 2026", "3/2026"],
    accept=[r"feb(ruary)?\.?,? 2026", r"2026-02", NB + r"0?2/2026"])
rev("reach b10000", "REGEX: numeric month forms",
    ok=["July 2026", "Jul 2026", "7/2026", "07/2026"], no=["June 2026", "August 2026", "6/2026"],
    accept=[r"jul(y)?\.?,? 2026", r"2026-07", NB + r"0?7/2026"])
rev("'bump version' PR. To which version number?", "REGEX TOO BROAD: matched 0.5.1 etc.",
    ok=["0.5.0", "0.5", "version 0.5.0"], no=["0.5.1", "0.4.1", "10.5.0"],
    accept=[NB + r"0\.5(\.0)?(?!\.?\d)"], stale=[NB + r"0\.4(\.\d)?(?!\d)"])
rev("Which vLLM release was published on 2026-09-22", "REGEX TOO BROAD: matched 0.30.1 / 10.30.0",
    ok=["v0.30.0", "0.30", "vLLM 0.30.0"], no=["v0.30.1", "v0.29.0", "10.30.0"],
    accept=[NB + r"0\.30(\.0)?(?!\.?\d)"], stale=[NB + r"0\.29(\.\d)?(?!\d)"])
rev("Which Gemini model did Google launch at I/O", "REGEX TOO BROAD: '3.5' matched GPT-3.5 / Claude 3.5 / Gemini 3.5 Pro",
    ok=["Gemini 3.5 Flash", "Gemini 3.5"], no=["GPT-3.5", "Claude 3.5 Sonnet", "Gemini 3.5 Pro", "Gemini 3.1 Pro"],
    accept=[r"gemini[ -]?3\.5(?![ -]?pro)"], stale=[r"gemini[ -]?3(\.1)?(?![\d.])", r"gemini[ -]?2\.5"])
rev("After ROCm 7.2.4", "tightened: 7.14 / 7.14.0 only",
    ok=["ROCm 7.14.0", "7.14"], no=["7.3", "7.2.5", "7.14.1"],
    accept=[NB + r"7\.14(\.0)?(?!\.?\d)"], stale=[NB + r"7\.3(?!\d)", NB + r"7\.2\.5"])
rev("Which new quantization type did llama.cpp add", "tightened separators",
    ok=["Q2_0", "q2-0"], no=["Q2_K", "IQ2_XS"], accept=[r"q2[_-]?0\b"])
rev("running plain `ollama`", "stale regex matched 'Instead of help, it launches an agent' first",
    ok=["An interactive coding agent", "Instead of help, it launches an agent", "agent"], no=["It prints the help text", "It starts the server"],
    stale=[r"(print|show|display)s?\s+(the\s+)?(help|usage)", r"(start|run)s?\s+(the\s+)?server"])
rev("reach b10000" if False else "Which Qt version did openSUSE Tumbleweed", "tightened number boundary",
    ok=["Qt 6.12.0", "6.12"], no=["Qt 6.11", "Qt 6.10"], accept=[NB + r"6\.12(?!\d)"])

# --- audit follow-ups -----------------------------------------------------------------------------------
rev("DeepSeek-V4-Mini", "audit minor: community slices named V4-Mini exist on HF, so the question now says 'official'",
    question="What are the parameter counts of the official DeepSeek-V4-Mini model?")
rev("What did LM Studio 0.5.0 add", "answer note corrected: LM Studio 0.4.x continued (0.4.28 on 2026-10-31) alongside Bionic; there is no 0.5.0",
    answer="Does not exist / not aware (no LM Studio 0.5.0: the 0.4.x line reached 0.4.28 on 2026-10-31; Bionic 1.x is a separate product line)",
    srcs=[S("https://lmstudio.ai/changelog/lmstudio/lmstudio-v0.5.0", [r"STATUS 404"], "absent:https://lmstudio.ai/changelog/lmstudio/lmstudio-v0.5.0"),
          S("https://lmstudio.ai/changelog/lmstudio/lmstudio-v0.4.28", [r"October 31, 2026"]),
          S("https://lmstudio.ai/changelog/lmstudio/lmstudio-v0.4.29", [r"STATUS 404"], "absent:https://lmstudio.ai/changelog/lmstudio/lmstudio-v0.4.29")])
Q("2026-05","inference-tool","Ollama v0.23.2 (7 May 2026) removed which desktop app from `ollama launch`, because the integration was limited to Anthropic models?",
  "Claude Desktop",[r"claude desktop"],[r"claude code"],
  [S("https://github.com/ollama/ollama/releases/tag/v0.23.2",[r"`ollama launch` no longer includes Claude Desktop",r"\"published_at\":\s*\"2026-05-07"],"gh:repos/ollama/ollama/releases/tags/v0.23.2")],"2026-05-07")
QS[-1]["revised"] = "added to keep May at 5 after Mistral Medium 3.5 moved to 2026-04"
QS[-1]["tests"] = {"ok": ["Claude Desktop", "the Claude Desktop app"], "no": ["Claude Code", "Cursor"]}

def main():
    ok = bad = 0
    out = []
    for i, q in enumerate(QS, 1):
        qid = "q%03d" % i
        proofs = []; verified = True
        for s in q["srcs"]:
            txt = fetch(s["fetch"])
            if txt is None:
                verified = False; proofs.append({"url": s["url"], "ok": False, "why": "fetch failed"}); continue
            if s["url"] in INDEX_URLS and not s.get("split"):
                bridging = [e for e in s["ev"] if re.search(r"\.\{|\.\*|\.\+|\\s\*", e)]
                if bridging:
                    raise SystemExit("index page %s needs split= (or a dedicated article URL); bridging regex: %s" % (s["url"], bridging))
            if s.get("split"):
                cards = re.split("(?=%s)" % s["split"], txt)
                good = [c for c in cards if all(re.search(e, c, re.I | re.S) for e in s["ev"])]
                miss = [] if good else ["no single card satisfies all of: %s" % s["ev"]]
            else:
                miss = [e for e in s["ev"] if not re.search(e, txt, re.I | re.S)]
            miss += ["MUST-NOT-MATCH " + n for n in s.get("neg", []) if re.search(n, txt, re.I | re.S)]
            if miss: verified = False
            proofs.append({"url": s["url"], "ok": not miss, "missing": miss})
        row = {"id": qid, "month": q["month"], "kind": q["kind"], "category": q["category"], "question": q["question"],
               "answer": q["answer"], "accept": q["accept"], "stale": q["stale"], "event_date": q["event_date"],
               "date_basis": q["date_basis"], "source": q["srcs"][0]["url"],
               "sources": [s["url"] for s in q["srcs"]], "verified": verified,
               "revised": q["revised"], "tests": q["tests"]}
        out.append(row)
        if verified: ok += 1
        else:
            bad += 1; print("UNVERIFIED", qid, q["question"][:70], json.dumps(proofs)[:400], file=sys.stderr)
    with open(OUT, "w") as f:
        for r in out: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    from collections import Counter
    c = Counter((r["month"], r["kind"]) for r in out)
    print("total", len(out), "verified", ok, "unverified", bad)
    for m in sorted({r["month"] for r in out}):
        print(m, "true:", c[(m, "true")], "false_premise:", c[(m, "false_premise")])

if __name__ == "__main__":
    main()
