import torch,time,sys
d=torch.device("cuda"); a=torch.randn(8192,8192,device=d); b=torch.randn(8192,8192,device=d)
end=time.time()+float(sys.argv[1]); n=0
while time.time()<end:
    c=a@b; n+=1
    if n%20==0: torch.cuda.synchronize()
torch.cuda.synchronize(); print("matmuls",n)
