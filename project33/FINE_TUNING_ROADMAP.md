# DIY Fine-Tuning Roadmap for Markdown Cleanup

## 0) Target Behavior (Non-Negotiable)
Your model must do one thing only:

- Input: noisy Uzbek markdown text
- Output: same content with corrected spacing and markdown structure
- No summarization
- No paraphrasing
- No adding or removing meaning

Definition of success:

- wording preserved
- markdown structure improved
- spacing and line breaks fixed

---

## 1) One-Day Build Order (Fastest Practical Path)

### Step 1: Build file pair manifest
Create a manifest from your 200 supervised pairs.

Required columns:

- file_id
- noisy_path
- clean_path
- split (train, val, test)

Acceptance criteria:

- every noisy file has exactly one clean file
- no missing pairs
- split is file-level (not chunk-level)

### Step 2: Build markdown block parser
Parse each file into typed blocks:

- heading
- paragraph
- list
- table
- code_fence
- quote
- blank

Acceptance criteria:

- parser is deterministic (same input -> same blocks)
- parser does not split inside table or code fence

### Step 3: Build chunk packer
Pack blocks into chunks using target size.

Recommended:

- target chars: 600 to 1400
- hard max chars: 1800
- overlap: 0 by default

Rules:

- never split inside code fence
- never split inside a single list item
- never split inside table
- prefer paragraph boundaries
- start new chunk at major heading when possible

Acceptance criteria:

- chunk boundaries are stable
- no broken markdown structures at chunk edges

### Step 4: Align noisy and clean chunks
Use same parser and packer for both sides, then align by normalized similarity.

Normalization for comparison:

- lowercase
- collapse repeated spaces
- normalize line breaks

Acceptance criteria:

- most chunk pairs align cleanly
- low-confidence pairs are flagged for review

### Step 5: Filter low-quality pairs
Keep only pairs that teach formatting correction.

Drop pairs when:

- noisy == clean after normalization
- too short (for example < 40 chars)
- too long (beyond model window policy)
- high content mismatch (likely bad alignment)

Acceptance criteria:

- non-trivial retained examples
- removed-identical rate is non-zero

### Step 6: Export dataset JSONL
Create:

- datasets/train.jsonl
- datasets/val.jsonl
- datasets/test.jsonl

Qwen sample row:

```json
{"instruction":"Fix markdown formatting and spacing only.","input":"noisy text...","output":"clean text..."}
```

mT5 sample row:

```json
{"source_text":"fix markdown formatting: noisy text...","target_text":"clean text..."}
```

Acceptance criteria:

- every line valid JSON
- no empty input/output
- no file leakage across splits

### Step 7: Train Qwen LoRA (your own code)
Recommended starter base:

- Qwen2.5 1.5B Instruct
- 4-bit loading
- LoRA rank 16 or 32
- lr around 1e-4 to 2e-4
- 2 to 4 epochs

Acceptance criteria:

- train and eval loss trend is downward
- adapter saved and reloadable

### Step 8: Train mT5 baseline (optional but useful)
Use Seq2Seq training as comparison.

Acceptance criteria:

- model generates non-empty cleaned text
- markdown structure mostly preserved

### Step 9: Evaluate on held-out test
Track:

- exact match rate
- character error rate
- markdown structure error rate

Human check:

- manually inspect at least 50 random predictions

Acceptance criteria:

- quality is better than your regex baseline on sampled files

### Step 10: Run batch inference on 1500 files
Pipeline:

1. read noisy file
2. parse and chunk with same chunker
3. run generation per chunk
4. stitch chunks in original order
5. write output markdown

Acceptance criteria:

- zero crashes on full batch
- failed chunks are logged for retry

### Step 11: Add post-validation plus retry
Checks after generation:

- broken heading syntax
- malformed list patterns
- suspicious leftover artifacts
- accidental content drop

Retry policy:

- rerun failed chunks with stricter decoding settings
- unresolved files go to review queue

### Step 12: Close loop with active learning
Take reviewed failures, add to supervised set, re-train once.

Acceptance criteria:

- second pass improves your measured metrics

---

## 2) Chunking Strategy (Practical Rules)

### Hard boundaries

- heading lines
- fenced code block start and end
- table block boundaries
- blank-line paragraph boundaries

### Packing policy

- append block if chunk stays under target size
- otherwise flush and start new chunk
- if a single block exceeds hard max, split by sentence fallback

### Sentence fallback splitter
Use only when a single paragraph is too large:

- split on sentence endings (. ! ? :)
- keep sentence order
- preserve original text exactly except boundary placement

### Reassembly

- join model outputs in original chunk order
- normalize only trailing spaces
- keep intentional blank lines between blocks

---

## 3) Quality Gates You Should Enforce

Before training:

- schema validation passed
- split leakage check passed
- dataset stats generated

After training:

- model can run deterministic inference
- outputs do not collapse into one long paragraph
- output length ratio to input stays in safe band (for example 0.8 to 1.2 for this task)

Before production batch:

- dry-run on 20 unseen files
- manual approval on sampled outputs

---

## 4) Suggested Project Layout

```text
project33/
  datasets/
    train.jsonl
    val.jsonl
    test.jsonl
  scripts/
    01_build_manifest.py
    02_chunk_markdown.py
    03_align_and_filter.py
    04_export_jsonl.py
    05_train_qwen_lora.py
    06_train_mt5.py
    07_infer_batch.py
    08_validate_outputs.py
  artifacts/
    qwen_lora/
    mt5/
  reports/
    dataset_stats.json
    eval_metrics.json
```

---

## 5) Minimal Definition of Done

You are done when all are true:

- training dataset is clean, aligned, and split correctly
- at least one fine-tuned model beats baseline on held-out samples
- full 1500-file batch completes
- failed files are isolated with clear reasons
- process is reproducible from scripts and 

---

## 6) Common Failure Modes (Watch Early)

- Data leakage: same source file appears across train and test
- Over-cleaning: model deletes content instead of formatting it
- Chunk drift: poor alignment causes wrong supervision
- Boundary damage: headings or list markers broken at chunk edges
- Non-deterministic decoding in production causing inconsistent formatting

---

## 7) Practical First Milestone

Complete this first:

1. build parser + chunker
2. generate 1000+ good training pairs
3. run one short Qwen LoRA training
4. test on 20 unseen files

If this milestone works, scale to full training and the 1500-file run.
