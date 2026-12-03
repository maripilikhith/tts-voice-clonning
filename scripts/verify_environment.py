import argparse
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--torch', action='store_true')
parser.add_argument('--output')
args = parser.parse_args()
report = {'python': sys.version, 'platform': platform.platform(), 'ffmpeg': shutil.which('ffmpeg'), 'node': shutil.which('node')}
result = subprocess.run(['nvidia-smi', '--query-gpu=name,driver_version,memory.total', '--format=csv,noheader'], capture_output=True, text=True) if shutil.which('nvidia-smi') else None
report['nvidia'] = result.stdout.strip() if result else 'not found; CPU mode available'
if args.torch:
    import torch
    report.update(torch=torch.__version__, cuda_runtime=torch.version.cuda, cuda_available=torch.cuda.is_available())
    if torch.cuda.is_available():
        report.update(gpu=torch.cuda.get_device_name(0), capability=torch.cuda.get_device_capability(0), architectures=torch.cuda.get_arch_list())
        if torch.cuda.get_device_capability(0)[0] >= 12 and (not torch.version.cuda or tuple(map(int, torch.version.cuda.split('.'))) < (12, 8)):
            raise RuntimeError('RTX 50 series requires the selected CUDA 12.8 or newer build.')
        a = torch.randn(256, 256, device='cuda')
        report['cuda_matrix_smoke'] = bool(torch.isfinite(a @ a).all().item())
        b = torch.nn.Conv1d(4, 8, 3).cuda()(torch.randn(1, 4, 128, device='cuda'))
        report['cuda_convolution_smoke'] = bool(torch.isfinite(b).all().item())
print(json.dumps(report, indent=2))
if args.output:
    Path(args.output).write_text(json.dumps(report, indent=2))
