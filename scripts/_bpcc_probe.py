from datasets import load_dataset

for cfg in ["bpcc-seed-latest", "daily", "samanantar-filtered"]:
    print("\n=== config:", cfg, "split: ben_Beng")
    try:
        ds = load_dataset("ai4bharat/BPCC", name=cfg, split="ben_Beng", streaming=True)
        print(ds.features)
        for i, row in enumerate(ds):
            print({k: (str(v)[:200] if not isinstance(v, (int, float)) else v) for k, v in row.items()})
            if i >= 0:
                break
    except Exception as e:
        print("ERROR", repr(e)[:500])
