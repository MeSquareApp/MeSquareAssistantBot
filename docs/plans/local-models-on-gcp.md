# Local chat and embedding models on GCP

The assistant keeps every current behavior. Chat and embeddings move off `https://llm-api.arc.vt.edu/api/v1` onto servers you run. The same containers run on a laptop and on one Google Compute Engine VM.

The app already sends OpenAI-style HTTP requests. `ChatOpenAI` and `OpenAI` in the generator, the topic detector, the retriever, and the ingest script take a base URL and a model name. The graph, the medication regex, the verifier regex, the SSE event names, and the `halfvec(2560)` column stay as they are.

## Decision

Run the chat model on one NVIDIA L4. Run `Qwen3-Embedding-4B` on CPU in a second container. Keep Supabase as the database. Keep the embedding width at 2560.

`gpt-oss-120b` stays the quality reference. The cloud default is the L4 setup below. OpenAI's release notes say the MXFP4 weights fit on one 80 GB GPU. Google's published on-demand price for `a2-ultragpu-1g` (one A100 80 GB) is $5.06879789 per hour. $300 pays for 59 hours of that VM. The on-demand H100 machine on the same sheet, `a3-highgpu-8g`, is $88.490000119 per hour for eight GPUs. $300 pays for 3.4 hours. A month of either machine is far past the credit.

An L4 VM is the machine the credit can carry. `g2-standard-8` is one L4, 8 vCPU, and 32 GiB of RAM at $0.853624312 per hour on the accelerator-optimized price sheet fetched 1 Dec 2026. $300 pays for 351 hours. Ten hours a day for 30 days is 300 hours, about $256, with the rest left for disk and a bad boot. Leaving the VM on for a full month is about $623 and does not fit.

`g2-standard-4` is cheaper at $0.706832276 per hour, and it has only 16 GiB of system RAM. vLLM plus the API plus an embedding process can run out of that RAM. Use `g2-standard-8` unless a boot on `g2-standard-4` stays under the RAM limit with the chat model loaded.

These figures are published list prices, not a bill. Spot prices on the same sheet were $0.510832 per hour for `g2-standard-8` and can change daily. A spot VM can stop mid-request. Use on-demand for any demo a person is watching.

Confirm the zone price in the console before the first boot. The sheet groups accelerator prices by region, and a different region changes the hour count.

## What the credit cannot do

A Free Trial billing account cannot attach a GPU. Google's free-trial page says you add GPUs only after you upgrade to a paid billing account. The remaining credit still applies until 90 days from signup. Usage past the credit charges the card on that account. Stop the VM when nobody is using it. A stopped VM does not bill GPU time. A disk still bills a few dollars a month.

The $300 credit does not pay for Vertex AI or for a partner model API when the trial started on or after 16 Nov 2026. This plan uses Compute Engine and your own weights, which the credit can pay for after the upgrade.

GPUs and TPUs are outside the Always Free tier. The free `e2-micro` has about 1 GiB of RAM. It can serve the API container. It cannot serve a chat model.

Cloud Run with an L4 is a worse fit. Google's price for an L4 with no zonal redundancy is $0.0001867 per second, about $0.67 per hour, before the required 4 vCPU and 16 GiB. Added together that is about $1.05 per hour, about $764 for a month always on. Google's own sample, a 12-hour daily peak with two instances, is $822.40 per month. Scale-to-zero also reloads the weights on the next request. The first chat after idle waits on that load.

## Free path

The free path that keeps answer speed is a computer you already have, with an NVIDIA GPU of at least 16 GB, running the same compose file. Embeddings stay on CPU. No GCP GPU is required for that.

Supabase stays the database on that path too. Copying it to Cloud SQL would spend the credit on a second Postgres.

## What has to stay true

The live product is `POST /internal/v1/chat/stream` and the two health routes.

SSE event names stay `status`, `token`, `citations`, `done`, and `error`.

Emergency keywords in `app/chat/nodes/topic_detector.py` still return the emergency disclaimer without a model call. The classifier still returns one of `emergency`, `cardiovascular_lifestyle`, or `off_topic`. An `OpenAIError` still falls through to `cardiovascular_lifestyle`.

The medication gate and the verifier stay regex checks. They do not call a model.

Retrieval stays cosine search on `rag.guideline_chunks.embedding`, top 4, minimum similarity 0.55.

`scripts/verify_rag.py` stays the retrieval gate. The vector length is 2560. At least 3 chunks come back. The top similarity is at least 0.70. The top hit matches the clinical keyword list. Database execution time stays at or under 25 ms.

`scripts/smoke_test.py` stays the chat gate for emergency, off-topic, medication, and lifestyle.

The CLI in `app/llm/chatbot.py` and the Streamlit app keep working, because they call the same graph or the same client settings.

Ingest stays a separate container. Docling and PyTorch do not go into the API image.

## Model choice

The L4 chat model is `Qwen/Qwen2.5-14B-Instruct-AWQ`. It fits in 24 GB with cache left for short clinical answers, and vLLM serves it with the OpenAI chat API the generator already uses.

`gpt-oss-20b` is the upgrade to try on that same L4 only if vLLM completes a 32-token chat completion on the L4 without an out-of-memory error. MXFP4 support on an L4 is not proven here. If that boot fails, stay on the Qwen 14B checkpoint. Do not switch the app code to a different client.

The embedding model is `Qwen/Qwen3-Embedding-4B`, the same family as `EMBEDDING_MODEL=Qwen3-Embedding-4B`, width 2560. A different width means a new column, a new HNSW index, and a full re-ingest. That work is out of this plan.

Query vectors from VT and from a local server can still disagree when the server adds a different instruction prefix. PR-3 measures that. A mismatch triggers a re-ingest with the local server. The column type does not change.

The topic detector uses the same chat model as the generator. A second small classifier is a later change, after a measured GPU-memory problem.

Weights live on a disk volume. They are not copied into the image.

The model port listens on the VM's private interface. The public firewall opens port 8001 for the API only.

## Landing order

```text
PR-1 settings
  -> PR-2 containers
       -> PR-3 embedding check
            -> PR-4 chat quality
                 -> PR-5 GCP VM
```

PR-1 branches from `develop`. Each later PR branches from the previous PR's head. None of these are independent.

PR-4 and PR-5 wait for your review before merge. PR-4 changes the words the assistant says. PR-5 spends money.

## PR-1. One settings object for both servers

- [ ] Depends on nothing. Branch from `develop`.
- [ ] Files this PR may edit: `app/core/config.py`, `app/llm/chatbot.py`, `app/chat/nodes/generator.py`, `app/chat/nodes/topic_detector.py`, `app/chat/nodes/retriever.py`, `app/utils/pdf_chunk_handler.py`, `scripts/ingest_guidelines.py`, `scripts/verify_rag.py`, `.env.example`, `README.md`.
- [ ] One change. `Settings` owns `chat_base_url`, `chat_api_key`, `chat_model`, `embed_base_url`, `embed_api_key`, and `embed_model`. Every caller uses that object. Nodes stop calling `os.getenv` for these values. If a new variable is empty, `Settings` reads the current `ARC_LLM_*`, `OPENAI_*`, and `EMBEDDING_MODEL` value so an existing `.env` still boots.
- [ ] Result you see. The process starts with two base URLs printed in one log line at startup. Chat and embeddings can point at different hosts.
- [ ] Unit. `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, and `uv run mypy --strict .` exit 0.
- [ ] Live. With the URLs still aimed at VT, `curl -N` the emergency prompt from `tests/smoke_prompts/emergency.json` against `POST /internal/v1/chat/stream`. The body contains `event: status`, `emergency`, and `event: done`. The keyword path must return before any model token.
- [ ] Perf. Metric is the time from request start to the `done` line on that emergency prompt. Probe is five `curl` runs, report the median. Measure `develop` first and write the median in the PR. Fail if the PR median is more than 100 ms above the `develop` median. The keyword path does no model work, so a larger gap means the settings load added blocking I/O.

## PR-2. Containers

- [ ] Depends on PR-1 merged, or stacked on PR-1's head.
- [ ] Files this PR may add: `Dockerfile`, `Dockerfile.ingest`, `docker-compose.yml`, `.dockerignore`. No application logic.
- [ ] One change. Compose runs three services. `api` is the FastAPI app on port 8001, built from `python:3.15-slim` with `uv sync` and no Docling. `chat` is vLLM's OpenAI server, GPU reserved, model `Qwen/Qwen2.5-14B-Instruct-AWQ`. `embed` is a CPU OpenAI-compatible embedding server for `Qwen/Qwen3-Embedding-4B`. A second compose profile, `ingest`, builds `Dockerfile.ingest` with Docling and is not started by default. If the `python:3.15-slim` tag does not exist, stop and change `requires-python` in a separate commit before substituting another base.
- [ ] Result you see. `docker compose up` prints a healthy `/health` body, a 2560-float embedding, and a short chat completion.
- [ ] Unit. `docker compose config` exits 0. `docker compose build api` exits 0.
- [ ] Live. `GET /health` returns `{"status":"healthy","service":"MeSquareAssistantBot"}`. `POST /v1/embeddings` on the embed service, with the default query from `scripts/verify_rag.py`, returns a vector of length 2560. `POST /v1/chat/completions` on the chat service returns a non-empty `choices[0].message.content` for the prompt `Reply with the single word ok`.
- [ ] Perf. Two metrics. Embedding p50 over five calls of that default query, measured from the API container so the number includes the hop to the embed service. Fail if p50 is over 1500 ms. Chat p50 time to the first completion byte over five calls of a 32-token request. Fail if p50 is over 8 seconds. There is no in-repo baseline for a local server. Record the five samples in the PR. If embed p50 fails, move `embed` onto the GPU and shrink the chat model in PR-4, then remeasure. Do not raise the fail number.

## PR-3. Embedding match against the stored index

- [ ] Depends on PR-2, and on a reachable Supabase database that already holds VT vectors.
- [ ] Files this PR may add: `scripts/compare_query_vectors.py`. It embeds one string through `embed_base_url` and through the VT URL, prints the cosine between those two vectors, and exits 1 when the cosine is under 0.99 or either vector length is not 2560.
- [ ] One change. The script is the check. No migration.
- [ ] Result you see. Either the cosine is at least 0.99, or you re-run `scripts/ingest_guidelines.py` against the local embed server and then `scripts/verify_rag.py` passes.
- [ ] Unit. A test feeds the script two hard-coded vectors and checks the cosine threshold, with no network.
- [ ] Live. Run the script against VT and the local embed service with the default query in `scripts/verify_rag.py`. On a pass, run `uv run python scripts/verify_rag.py` with `embed_base_url` set to the local service. On a fail, re-ingest, then run `verify_rag.py` the same way. Pass means exit 0. That includes at least 3 chunks, top similarity at least 0.70, a clinical keyword hit, and database execution time at or under 25 ms.
- [ ] Perf. Metric is the database execution time printed by `verify_rag.py`. Probe is that script. Measure it on `develop` against VT first and write the milliseconds in the PR. Fail if the local-embed run is over 25 ms, which is the budget already in the script. A re-ingest that only rewrites vectors should not change the HNSW plan. If it does, stop and inspect the index before changing the query.

## PR-4. Chat quality on the local model

- [ ] Depends on PR-3 passing, so retrieval is using local vectors that satisfy `verify_rag.py`.
- [ ] Review gate. This PR changes answers a person reads. Wait for an operator review before merge.
- [ ] Files this PR may edit: `docker-compose.yml` for the chat model tag, and `app/chat/nodes/generator.py` only if the live SSE check shows no `event: token` line. The allowed code change is to stream the generator with `astream` so `on_chat_model_stream` fires. No prompt rewrite in this PR.
- [ ] One change. Prove the local chat model passes the smoke suites, and fix streaming only if the live check fails.
- [ ] Result you see. `uv run python scripts/smoke_test.py` exits 0 against the compose stack. A lifestyle `curl` shows `event: token` before `event: citations`.
- [ ] Unit. `uv run pytest` exits 0. The existing SSE tests stay as they are.
- [ ] Live. Run all four smoke categories. Emergency and medication prompts still take the early exit and include `event: done`. Off-topic prompts return `off_topic`. Lifestyle prompts return `success`, the expected keyword, and at least one citation. Then `curl -N` the LIFE-001 prompt from `tests/smoke_prompts/lifestyle_guidance.json` at `POST /internal/v1/chat/stream` and save the body.
- [ ] Perf. Metric is time to the first `event: token` line on LIFE-001, median of five curls. If a VT key is available, measure `develop` first and write that median in the PR. Fail if the local median is over 8 seconds, and also fail if it is more than twice the VT median when that median exists. The limiter is GPU decode plus retrieval. Record embed time from PR-2 next to this number so a slow retrieval is not blamed on the chat model. Five samples will not separate a 10 percent gap. They will catch a multi-second miss.

## PR-5. One GPU VM on GCP

- [ ] Depends on PR-2 for the images, and the live boxes below wait until PR-4 has passed on that VM.
- [ ] Review gate. Starting the VM spends credit and can charge the card after the credit is gone.
- [ ] Files this PR may add: `docs/runbooks/gcp-l4-vm.md` and `scripts/gcp/startup.sh`. The script installs the NVIDIA driver, starts Docker, and runs `docker compose up` for `api`, `chat`, and `embed`. The runbook is the only place with `gcloud` commands.
- [ ] One change. A stopped-by-default `g2-standard-8` in a zone that has L4 capacity, 100 GB balanced persistent disk, port 8001 open, model ports closed to the public internet.
- [ ] Result you see. From your machine, the same LIFE-001 `curl` that passed in PR-4 passes against the VM's public port. `gcloud compute instances stop` ends GPU billing. You can show the stop in the billing view before you walk away.
- [ ] Unit. `shellcheck scripts/gcp/startup.sh` exits 0. `docker compose config` still exits 0.
- [ ] Live. Upgrade the billing account to paid before any GPU command. Create the VM. Wait until `GET /health` and `GET /health/db` both return healthy. Run `scripts/smoke_test.py` with the API URL set to the VM. Then stop the VM and confirm `gcloud compute instances describe` shows `TERMINATED`.
- [ ] Perf. Repeat the PR-4 first-token probe against the VM URL, five curls, after one warm-up curl. Fail on the same rule, median over 8 seconds or more than twice the VT median. Also record the disk size and the on-demand hour price shown in the console at create time. If that price times 351 hours is over $300, stop and resize before leaving the VM running.

## Unproven

This session did not boot a GPU, did not call VT, and did not read the Supabase row count.

Whether vLLM on an L4 can load `gpt-oss-20b` is unchecked. PR-4's boot is the check.

Whether local `Qwen3-Embedding-4B` matches the stored VT vectors is unchecked. PR-3 is the check.

First-token latency on the chosen model is unchecked. The 8 second fail number is a product limit, not a measurement.

Spot capacity and the exact zone price are unchecked. The console price at create time replaces the sheet price.

How many guideline rows are stored, and whether they fit the Supabase free quota, is unchecked. Run `select count(*) from rag.guideline_chunks` before PR-3.

`tests/test_streaming_api.py` calls the real graph for the lifestyle case. It passes only when a model is reachable and the stream emits `event: token`. PR-4 is the first run that treats that as a live check against the local server.
