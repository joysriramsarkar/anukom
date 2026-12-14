import traceback
import kaggle

print("kaggle pkg:", getattr(kaggle, "__version__", "?"))
api = kaggle.api
try:
    resp = api.dataset_create_new(folder="kaggle/backup-bnja-upload", public=False, quiet=False)
    print("RESP:", resp)
except Exception as e:
    traceback.print_exc()
    print("ERR:", repr(e))
