# Attribution and licensing

## Project license

The [MIT License](../LICENSE) covers ToolTrial’s original code and documentation.
Keep the copyright and permission notice with copies or substantial portions of
the software. Third-party assets, packages, models and services retain their own
terms.

## Models and inference provider

- **Qwen2.5-0.5B-Instruct** is from the Qwen team. The
  [official model card](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) identifies
  Apache-2.0. ToolTrial's historical experiment used a Q4_K_M quantization and
  constrained label generation; see [capture provenance](experiment.md).
- **GPT-OSS 120B** is an OpenAI open-weight model. The
  [official model card](https://openai.com/index/gpt-oss-model-card/) identifies
  Apache-2.0 and the gpt-oss usage policy. ToolTrial distributes reviewed synthetic
  decisions and measurements, not OpenAI model weights.
- **Groq** supplied the inference service for the recorded GPT-OSS experiment.
  Provider, model identifier, settings and capture hashes are recorded in the
  [manifest](../evidence/gpt-oss-120b.json). This is not an endorsement or an
  affiliation. Optional live requests are subject to the provider's current terms
  and quota; see the [provider references](tt-003a-hosted.md#provider-references).

Model names remain attributed to their respective creators. No model weights,
private raw provider responses or credentials are redistributed. Model licensing
does not establish ownership of the ToolTrial project or guarantee reuse rights
for every possible provider output.

## Fonts and interface assets

The React build bundles local font assets from pinned Fontsource packages:

| Asset | Attribution | Included notice |
| --- | --- | --- |
| Inter | The Inter Project Authors; SIL Open Font License 1.1 | [Inter OFL](licenses/Inter-OFL.txt) |
| JetBrains Mono | The JetBrains Mono Project Authors; SIL Open Font License 1.1 | [JetBrains Mono OFL](licenses/JetBrainsMono-OFL.txt) |
| Lucide icons | Lucide Icons and Contributors; ISC | [Lucide ISC](licenses/Lucide-ISC.txt) |

The notices are copied unchanged from the installed, lockfile-pinned packages.
React, Vite, FastAPI and other dependencies retain their own package licenses.
The ToolTrial mark is an inline SVG in the project source; screenshots and the new
walkthrough capture the actual app using synthetic benchmark data, not stock or
generated mockups. The older demonstration remains a historical artifact.

Before distributing a standalone production bundle, include applicable third-party
notices with that distribution as well as the [project license](../LICENSE).
