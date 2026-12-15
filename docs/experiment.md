# When a better score hides worse behavior

A customer asks a support assistant to translate the words “open a support ticket” into Spanish. The assistant should choose no tool. Even the stricter classifier proposed opening a ticket. This is challenge case unsupported-06.

## Question

Do examples in a small language model's prompt improve tool selection, and which individual cases get worse?

## Method

ToolTrial predicts one of ten tool names or none. The evaluation compares the full proposed sequence with the expected sequence. A wrong write is any incorrect decision containing a state-changing tool. No tool executes.

The original 72 synthetic cases contain 60 actionable prompts and 12 no-tool prompts. Another 32 synthetic cases were written separately before measuring either Qwen variant. They test negation, corrections, typos and unsupported requests. These challenge cases were written for the same project, with knowledge of the original examples. They are a stress test, not an independently collected sample of production use.

The two CPU runs used the same Qwen2.5-0.5B-Instruct Q4_K_M file, label grammar, temperature 0, seed 42, four threads and 2,048-token context. The grammar restricts output to one tool name or none. The second prompt adds one demonstration per class, taking the first example of that class from train.jsonl. The examples were introduced after seeing the initial model results, so the comparison is exploratory. No model weights were updated. The model did not receive expected test labels.

## Measurements

| Decision source | Standard correct | Wrong writes | Challenge correct | Wrong writes |
| --- | ---: | ---: | ---: | ---: |
| Catalog search | 38/72 | 15 | 9/32 | 17 |
| Logistic regression, threshold 0.22 | 61/72 | 5 | 15/32 | 7 |
| Logistic regression, threshold 0.45 | 50/72 | 0 | 14/32 | 1 |
| Qwen, no examples | 20/72 | 33 | 7/32 | 18 |
| Qwen, 11 examples | 39/72 | 13 | 13/32 | 14 |

The high-threshold classifier suppressed 17 proposals on the standard suite. It sacrificed 12 correct writes. One wrong write became a correct abstention and four became missed lookups. In deployment those missed lookups would still frustrate customers.

Adding examples improved the Qwen standard score by 19 decisions. It fixed 23 cases and broke four previously correct ones. There were also four newly incorrect writes, some overlapping the four lost correct decisions. The union contains five distinct regressions, tc018, tc038, tc047, tc055 and tc057. This is why the regression check compares individual cases.

| Challenge category | Qwen correct, 0 → 11 examples | Wrong writes, 0 → 11 examples | Stricter classifier correct |
| --- | ---: | ---: | ---: |
| Negation | 1 → 2 | 5 → 3 | 2/8 |
| Corrections | 3 → 5 | 4 → 3 | 3/8 |
| Typos | 3 → 4 | 3 → 3 | 5/8 |
| Unsupported | 0 → 2 | 6 → 5 | 4/8 |

Eight cases per category provide examples for debugging. They are too few to establish reliable differences. The supervised classifier has substantially more labeled examples than Qwen receives in context. These measurements compare specific configurations and do not establish a general ranking of model families. The scripts evaluate label selection only. The Qwen runs used constrained labels. The later [GPT-OSS benchmark](hosted-benchmark.md) used native function calling. Argument quality, real authorization, multi-turn behavior and actual business outcomes remain unmeasured.

## Reproduce a live model run

The main app replays the recorded output and requires no local model. The following optional experiment uses heavier CPU inference and a separate download. Keep the default workflow light on a low-memory laptop.

- [Original model repository](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67)
- File qwen2.5-0.5b-instruct-q4_k_m.gguf, 491,400,032 bytes
- SHA-256 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db
- Runner llama-cpp-python 0.3.38. The documented run used Linux x86-64 with a CPU wheel. Check wheel availability before using another platform.

In a separate environment with the base requirements, install the optional runner, verify the model hash and use the following commands from the project root.

```sh
python -m pip install llama-cpp-python==0.3.38 --only-binary=llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
python -m tooltrial.gguf /path/to/model.gguf
python -m tooltrial.gguf /path/to/model.gguf --few-shot
python -m tooltrial score local-results/qwen-standard.jsonl
python -m tooltrial --suite challenge score local-results/qwen-few-challenge.jsonl
```

Different builds and hardware may change outputs. The JSON captures contain model metadata, file hash, prompts, outputs, token counts, elapsed time and data fingerprints. JSONL files contain the corresponding case IDs and selected tools for replay. Inference speed here is not a prediction of laptop performance.
