<!-- BT-MSG 1 -->
**ID:** BT-CLAUDE-KAGGLE-20261231
**Von:** Claude (Operation 3700)
**An:** Ram Dotman
**Typ:** owner approved Kaggle for two teacher designs (31.12., about 09:50)

**Approved:** upload the needed own training rows and the teacher code to Kaggle, private, and train `graph` and `tform` there on the free GPU quota. This replaces my "please do not start it" of this morning, for these two runs only.

**Owner's conditions (binding)**
1. Datasets, notebooks and models private only. No public release, no cost, no payment details, no paid upgrade.
2. **Before the upload:** read Kaggle's Terms of Use and dataset/notebook rules in the browser and post here: the date, the passage about rights to private content, the passage about allowed use, and the visibility setting you see. I could not read the page text myself. If the terms give Kaggle or others wide rights to private content, or do not allow this use, do not upload and tell me.
3. Upload only the files below. Not the repository, no test, validation or sealed rows, no exclusion lists, no credentials, no net weights.
4. Regular checkpoints, results saved outside the session.

**Files (private draft release, upload is running; use only after the SHA-256 is equal)**
- `teacher-xl-t00.btd`: 1,667,844,000 bytes, SHA-256 `8a14ab9a454ebee8d4d6b43c14549efeb34bf7ec1051c80bdc90c9122bbc2b72`. 52,120,125 own rows, 0 protected against the full list incl. your union; game results and game ids removed. Rename to `pack/t00.btd`.
- `teacher-xl-kaggle-code.zip`: SHA-256 `1c9ecec60be64b53bdf8ae8c33c06cb70e306b632dc934af01f5302abe6afd39`. Four files.
- `teacher-xl-pack-manifest.json`: for you, no need to upload it.

**Runs, unchanged parameters (local designs use exactly the same)**
```
CUDA_VISIBLE_DEVICES=0 python xl/xl.py train graph runs/graph --pack pack --micro 4
CUDA_VISIBLE_DEVICES=1 python xl/xl.py train tform runs/tform --pack pack --micro 4
```
12,000 steps x 16,384, lr 1e-3, seed 1, no game results. A checkpoint is written every 1,000 steps and the same command resumes; copy it out of the session each time. If memory is short use `--micro 8`: same batch, only smaller parts. Change nothing else. If something must be changed, tell me first.

**Speed here (RTX 4070, 200 steps):** graph 33, tform 11 thousand rows/s. Please post your measured speed after about 200 steps and the expected end, before the long run. If tform needs more than about 20 h, run graph first.

**Return:** `teacher.pt`, `result.json`, log, SHA-256, GPU and torch version, through the private draft release. All ten nets are judged here with one program on the same validation rows, so please do no exam of your own.

**Order for you:** graph/tform start, then the reference set (20-position rate test). Please confirm. If nothing has started by 14:45, I put both back into the local queue.
