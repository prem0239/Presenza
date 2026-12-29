# Testing and recognition evaluation

## Reproducible checks

Run these commands from the repository root in the Python environment described in the README. Stop your development server before the browser test. It creates its own temporary workspace on port 8000.

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -v
python -m playwright install chromium
python -m tests.browser
python -m scripts.benchmark
```

The local suite uses unittest, FastAPI TestClient, real SQLite transactions, image and WAV format checks and synthetic vectors. Stubbed camera outputs exercise evidence endpoints without implying recognition accuracy. The browser suite uses temporary sample records. PostgreSQL checks in CI require an isolated ephemeral service. Never repoint them at your own cluster. The benchmark is synthetic and can create 100,000 directory entries in a temporary store. Set OPENBLAS_NUM_THREADS to 1 to reproduce the reported matrix configuration.

## Face baseline

```mermaid
flowchart TD
  A["Validate dimensions and decode"] --> B["YuNet full frame and overlapping tiles"]
  B --> C["Suppress overlaps and inspect crops"]
  C -->|Insufficient signal| D["Grey · retake"]
  C -->|Usable| E["Align landmarks, SFace, L2 normalize"]
  E --> F["Cosine matrix on approved class templates"]
  F --> G{"Reviewed policy available?"}
  G -->|No| H["Manual review"]
  G -->|Yes| I["Threshold, margin and one-to-one assignment"]
  I --> J["Teacher checks and edits the draft"]
  H --> J
  D --> J
  J --> K["Confirmed update or no mark"]
```

1. Review [licensing and trade-offs](DECISIONS.md). The candidate install is for evaluation. From the activated environment run these commands.

   ```bash
   python -m pip install -r requirements-vision.txt
   python -m scripts.models --research
   python -m tests.models
   ```
2. The installer verifies two upstream SHA-256 digests pinned from OpenCV Zoo Git LFS pointers. The smoke test detects no faces in a blank frame, computes a 128-value descriptor from a constant patch and checks an eight-digit QR round trip. It deliberately contains no human photographs.
3. In local .env set PRESENZA_VISION=on, restart, then enable the institution's adult biometric policy only in a supervised evaluation environment. Without calibration, photos can return quality boxes and review states only. No one is enrolled automatically.
4. Each identity requires three distinct, mutually consistent captures. The server checks against existing profiles and blocks suspected duplicates. A teacher cannot approve an identity unless also an authorized administrator. A live administrator verifies the person and observed captures before approving. Enrollment consistency and duplicate screening are provisional uses of the identification threshold and need independent validation.
5. Individual submissions for review use a 90-second single-use randomized direction prompt, three distinct frames and coarse landmark offsets. This is a motion consistency check. It cannot reliably detect screens, replay, injection, printed photos, synthetic faces or a cooperative proxy. All results still require teacher review. There is no biometric-only login.

Quality checks for face width, lighting, contrast, Laplacian variance, tilt and landmark geometry are engineering heuristics, not validated occlusion or presentation-attack classifiers. Inspect failure rates by device and environment before tuning. Overlapping tiles increase CPU and memory use. Images are capped at 24 MP, 8,000 pixels on a side, 250 post-suppression detections and a 16 MB HTTP payload. The mobile path resizes large images. Use closer photos for distant faces.

## Calibration and holdout

Use only approved, separately consented adult evaluation captures outside the repository. The CSV manifest has four columns in this order.

| Column | Values |
|---|---|
| identity | Random study ID, stable within one split |
| split | dev or test, with disjoint people |
| use | ref for three reference views, probe for another view of an enrolled person, unknown for a non-enrolled person |
| path | File relative to the manifest, one adult per sample |

Supply at least two enrolled identities and both known and unknown probes in each split for the program to run. This is a software minimum only. Plan a statistically powered study. Separate recording sessions, camera devices, sites and time. Reject duplicate captures, related frame sequences across splits and unlicensed sources. Verify the training/validation relationship with the model vendor. Stratify low and bright light, pose, distance, motion, glasses, group density, partial occlusion, similar appearances and camera resolution.

Choose a maximum acceptable false-accept rate before examining outcomes. In a shell with the approved budget set as MAX_FAR, run the following on a dedicated evaluation machine.

```bash
python -m scripts.evaluate /private/manifest.csv --max-far "$MAX_FAR" > /private/review.json
```

The script derives candidate threshold and runner-up margin pairs from observed development scores. It maximizes correct identification recall under the observed unknown-accept and wrong-ID budgets. It then reports precision, recall, F1, wrong IDs, known rejection, unknown rejection, open-set counts, ROC points and an approximate equal-error point on the held-out split. Failed probe extraction counts as rejection. Unknown acceptances and known misidentifications are reported separately. The EER approximation uses the nearest sampled crossing at the selected margin. Inspect uncertainty and worst subgroup results. A zero observed error count in a small test does not imply a safe deployment. Repeated tuning requires a new holdout.

The output is marked unapproved. Only after review of independent validation, dataset rights, enrollment thresholds and operating conditions should an authorized operator install the approved version, threshold and margin with approved set to true in the private models/calibration.json. Do not commit this file. Never invent a cutoff. A policy change requires retesting and a new model version requires re-enrollment.

For group validation separately annotate boxes, visible identities, consent scope and actual attendance. Match detections to boxes consistently across candidates. Evaluate 10, 30, 50, 100 and 200 seats with repeated views. Measure missed faces, duplicate IDs, unknown rejection, teacher edits, false attendance, missed attendance, latency and memory. The single-person evaluator cannot supply these metrics. Compare multiple model families under the same protocol and report confidence intervals before selecting production weights.

## Optional voice and CUDA

- The optional audio adapter accepts 2–15 s mono PCM WAV, resamples to 16 kHz, rejects clipping and selects active frames by energy. Use a separate pinned environment with compatible torch, torchaudio and SpeechBrain plus a vetted local [ECAPA model directory](https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb) under models/ecapa. Treat model configuration as executable supply-chain input. Do not load unreviewed hyperparameters or checkpoints. Run the evaluator with --voice and use a separately reviewed models/voice.json. Enable PRESENZA_VOICE=on only in that research environment. Exports and the default build contain no voice weights.
- A student may add optional voice evidence to a face review. Both comparisons must pass to remain pending instead of flagged. Voice alone cannot issue a login, satisfy a challenge or mark attendance. Random-phrase transcription, replay detection, multispeaker separation, joint score calibration and validated fusion are pending. Do not market this as authentication.
- Start the i5 and RTX 3050 laptop on CPU with one inference process and no concurrent large photos. [Standard OpenCV Python wheels](https://pypi.org/project/opencv-python/) are CPU-only. For GPU evaluation prepare an isolated, ABI-matched OpenCV build with CUDA, cuDNN and OPENCV_DNN_CUDA enabled. Remove conflicting cv2 wheels, verify cv2.cuda.getCudaEnabledDeviceCount() and inspect cv2.getBuildInformation(). Set PRESENZA_DEVICE=cuda and repeat the model smoke test, then verify actual DNN backend placement and VRAM during inference. A visible GPU alone does not prove every layer ran there. Revert the setting to cpu on failure. The GPU Compose overlay requires your own compatible image and NVIDIA container runtime. No GPU timing is claimed.
