import glob
import torch
import transformers
import peft

print("torch", torch.__version__, "| transformers", transformers.__version__, "| peft", peft.__version__)
print("cuda:", torch.cuda.is_available())
if torch.cuda.is_available():
    p = torch.cuda.get_device_properties(0)
    print("gpu:", torch.cuda.get_device_name(0), f"{p.total_memory // 1024 // 1024} MB", "bf16:", torch.cuda.is_bf16_supported())
print("mt5 local dirs:", glob.glob("models/mt5-base") + glob.glob("/home/joy/.cache/huggingface/hub/models--google--mt5-base"))
print("spiece:", glob.glob("**/spiece.model", recursive=True)[:3])
print("adapter v2 exists:", glob.glob("kaggle/output-mt5-v2/anukom-base-v1/adapter_config.json"))
