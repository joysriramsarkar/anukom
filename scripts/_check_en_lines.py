from pathlib import Path

en = Path("data/raw/opus/ALT/ALT.bn-en.en").read_text(encoding="utf-8").splitlines()
bn = Path("data/raw/opus/ALT/ALT.bn-en.bn").read_text(encoding="utf-8").splitlines()
for ln in [2, 3, 6, 27, 30, 91, 218, 274, 306, 604, 680, 921, 922, 1466, 1565]:
    print(f"\n--- line {ln} EN: {en[ln-1][:220]}")
    print(f"    line {ln} BN(en-file): {bn[ln-1][:170]}")
# chamunda: find line by keyword in bn-ja raw already known? search en for Naina
for i, l in enumerate(en):
    if "Naina Devi" in l or "Chamunda" in l:
        print(f"\nEN chamunda line {i+1}: {l[:220]}")
        break
for i, l in enumerate(en):
    if "Popov" in l:
        print(f"EN popov line {i+1}: {l[:220]}")
