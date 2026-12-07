# cuDNN smoke + correctness test: GPU results vs CPU reference, then a timed training loop.
import time, sys, torch, torch.nn as nn, torch.nn.functional as F
torch.manual_seed(0)
dev = "cuda"
print("torch", torch.__version__, "cuda", torch.version.cuda, "cudnn", torch.backends.cudnn.version(),
      "avail", torch.backends.cudnn.is_available(), torch.cuda.get_device_name(0), flush=True)
fails = 0
def check(name, fn, tol=1e-3):
    global fails
    try:
        t = time.time()
        g, c = fn()
        torch.cuda.synchronize()
        err = max((a.float().cpu() - b.float()).abs().max().item() / (b.float().abs().max().item() + 1e-6)
                  for a, b in zip(g, c))
        ok = err < tol
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'} {name}: rel_err={err:.2e} {time.time()-t:.2f}s", flush=True)
    except Exception as e:
        fails += 1
        print(f"FAIL {name}: {type(e).__name__}: {str(e)[:300]}", flush=True)

def conv_fb(bench, dtype=torch.float32, tol=1e-3):
    def f():
        torch.backends.cudnn.benchmark = bench
        x = torch.randn(8, 64, 56, 56); w = torch.randn(128, 64, 3, 3) * 0.05
        xg = x.to(dev, dtype).requires_grad_(); wg = w.to(dev, dtype).requires_grad_()
        xc = x.clone().requires_grad_(); wc = w.clone().requires_grad_()
        yg = F.conv2d(xg, wg, padding=1); yc = F.conv2d(xc, wc, padding=1)
        yg.square().mean().backward(); yc.square().mean().backward()
        return (yg, xg.grad, wg.grad), (yc, xc.grad, wc.grad)
    return f

check("conv2d fwd+bwd fp32", conv_fb(False))
check("conv2d fwd+bwd fp32 benchmark=True (algo search)", conv_fb(True))
check("conv2d fwd+bwd fp16", conv_fb(False, torch.float16), tol=2e-2)
def misc():
    x = torch.randn(4, 32, 28, 28)
    ops = [lambda t: F.conv_transpose2d(t, torch.ones(32, 16, 4, 4, device=t.device) * 0.01, stride=2),
           lambda t: F.conv2d(t, torch.ones(32, 1, 3, 3, device=t.device) * 0.1, groups=32, padding=1),
           lambda t: F.batch_norm(t, None, None, training=True),
           lambda t: F.max_pool2d(t, 2), lambda t: F.avg_pool2d(t, 2)]
    return [o(x.to(dev)) for o in ops], [o(x) for o in ops]
check("conv_transpose/depthwise/batchnorm/pool", misc)
def lstm():
    torch.manual_seed(1); m = nn.LSTM(64, 128, num_layers=2, batch_first=True)
    x = torch.randn(4, 50, 64)
    yc, _ = m(x); mg = m.to(dev); yg, _ = mg(x.to(dev))
    return (yg,), (yc,)
check("LSTM (cuDNN RNN)", lstm)

# training loop: small ResNet-ish CNN on random data
class Net(nn.Module):
    def __init__(s):
        super().__init__()
        L = []; c = 3
        for o in (64, 128, 256, 512):
            L += [nn.Conv2d(c, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU(), nn.Conv2d(o, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU(), nn.MaxPool2d(2)]; c = o
        s.f = nn.Sequential(*L); s.h = nn.Linear(512, 10)
    def forward(s, x): return s.h(s.f(x).mean((2, 3)))
try:
    torch.backends.cudnn.benchmark = True
    net = Net().to(dev); opt = torch.optim.SGD(net.parameters(), lr=0.01)
    x = torch.randn(64, 3, 128, 128, device=dev); y = torch.randint(0, 10, (64,), device=dev)
    for i in range(3):
        opt.zero_grad(); F.cross_entropy(net(x), y).backward(); opt.step()
    torch.cuda.synchronize(); t = time.time(); n = 20
    for i in range(n):
        opt.zero_grad(); loss = F.cross_entropy(net(x), y); loss.backward(); opt.step()
    torch.cuda.synchronize(); dt = (time.time() - t) / n
    print(f"PASS train CNN: {dt*1000:.1f} ms/step ({64/dt:.0f} img/s), loss {loss.item():.3f}", flush=True)
except Exception as e:
    fails += 1; print(f"FAIL train CNN: {type(e).__name__}: {str(e)[:300]}", flush=True)
print("RESULT", "ALL PASS" if fails == 0 else f"{fails} FAIL(S)")
sys.exit(1 if fails else 0)
