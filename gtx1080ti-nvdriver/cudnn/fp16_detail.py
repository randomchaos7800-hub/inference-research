import torch, torch.nn.functional as F
torch.manual_seed(0)
x = torch.randn(8, 64, 56, 56); w = torch.randn(128, 64, 3, 3) * 0.05
def run(dev, dt, xin, win):
    xg = xin.detach().to(dev, dt).clone().requires_grad_(); wg = win.detach().to(dev, dt).clone().requires_grad_()
    y = F.conv2d(xg, wg, padding=1); y.float().square().mean().backward()
    return [t.float().cpu() for t in (y, xg.grad, wg.grad)]
# reference: fp32 on CPU from the SAME fp16-rounded inputs
xr, wr = x.half().float(), w.half().float()
ref = run("cpu", torch.float32, xr, wr)
g16 = run("cuda", torch.float16, x, w)
g32 = run("cuda", torch.float32, xr, wr)
for name, a, b, c in zip(("y", "dx", "dw"), g16, g32, ref):
    rel = lambda p, q: ((p - q).abs().max() / q.abs().max()).item()
    print(f"{name}: gpu16 vs cpu32 {rel(a,c):.2e}  gpu32 vs cpu32 {rel(b,c):.2e}  mean|g16-ref|/mean|ref| {((a-c).abs().mean()/c.abs().mean()).item():.2e}")
