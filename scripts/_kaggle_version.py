import traceback
import kaggle

api = kaggle.api
try:
    resp = api.dataset_create_version(
        folder="kaggle/backup-bnja-upload2",
        version_notes="Add bn_ja_pairs_1001_1300 (300 pairs, social media/tech); total 1482 pairs in 26 categories",
        quiet=False,
    )
    print("RESP:", resp)
except Exception:
    traceback.print_exc()
