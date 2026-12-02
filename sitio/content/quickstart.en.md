# From your JSON to a .mini workflow

A company receives complaints and questions. Its app asks AI to interpret each message and create a **ticket**: an object with a title, category and priority. It needs **JSON** to store and assign those objects.

`.mini` changes how AI writes the data. A **contract** declares fields, order and types. A **prompt** is instruction text teaching AI that format. The **workflow** is code that validates the response, uses Repair and delivers the same JSON to your app.

[See the 20-ticket use case first](/flujo/). Replay it without an API key and inspect validation and repair.

## 1. Install and open the wizard

[Download the package](/downloads/mini-format-1.3.4.zip) and extract it. From that directory:

```sh
python -m pip install --no-index mini_format-1.3.4-py3-none-any.whl
mini setup
```

The wizard asks for **Spanish or English first**. Choose JSON your AI already generated, define fields or use the support example. Include representative fields and types; add samples for optional fields and different structures.

Choose a short name and a new directory such as `.mini`. The contract defines fields and types; the prompt explains the AI output format. Both are generated.

## 2. Test before integration

Open `.mini/try-prompt.md` and paste its **contents** into your AI. It includes the format in your selected language and requests 20 fictional records for the same use case. A file path alone does not give AI those instructions.

Save the response as `response.mini` and check it:

```sh
python .mini/validator.py response.mini
```

The first response may already be valid. Repair removes Markdown wrappers, BOM and Windows line endings. Incorrect types or missing data require an AI correction.

```sh
python .mini/repair.py response.mini --out corrected.mini
```

Pending errors mean no usable repaired response was produced. [The complete example](/flujo/) shows the workflow requesting only the incorrect line, then checking the whole result again.

## 3. Connect your application workflow

`mini setup` offers **I do not have a workflow yet**, **Select my file** or **Search my project**. Choose the file where your code calls AI. Setup prepares integration instructions and, for supported Python, offers to review or apply the change with an original backup.

No code yet? Keep the toolkit. The resume command is saved in `README.md` and `GUIA.md`. Once you have the file, replace its path in:

```sh
mini integrate path/to/app.py --bundle .mini --lang en
```

Locate the call requesting JSON. The command prepares `integration/INTEGRATE.md` with actual contract and prompt paths and a diff for compatible code. Add `--apply` for one of the supported Python patterns; it retains a backup. Supported: the OpenAI SDK (`chat.completions.create` followed by `json.loads`) and a `requests.post` or `httpx.post` call to a chat endpoint that requests a JSON `response_format`, such as the DeepSeek API. In that case only the call changes: the app keeps its URL, headers, error handling and JSON reader. A response cut by the output limit keeps its complete records and only the missing ones are requested.

For other SDKs, asynchronous code or languages, give the guide to your coding AI. Read the generated prompt, change the call's output format and connect its callback to `Workflow.run`. Disable API JSON-only mode to receive .mini.

**The complete flow:** task → AI → .mini → validate → Repair → optional AI correction → revalidate → JSON. The app gets data only when the entire response validates. Require an expected record count to block incomplete batches.

[See integration code](/docs/build/).

## 4. Replay a complete run

From the package directory:

```sh
python examples/flujo-soporte/run.py
```

There are 20 messages, a saved .mini response and a one-line correction. The actual workflow delivers `output/soporte/result.json` and saves `history.json`. Responses were authored by Muse; errors were inserted for illustration, not to measure AI reliability.

For the local form with recorded and live AI modes:

```sh
python examples/flujo-soporte/run.py --serve
```

Open the printed address. The form asks for an API key and model only in live mode. The key stays in memory and is not stored in history. Real calls and corrections have provider costs. Integrate your own callback to keep your provider.

## Already describing your data with JSON Schema or Pydantic?

You do not need samples: the contract is generated from the schema your system already uses.

```sh
mini from-schema ticket.schema.json -p tk --out contract.json
mini prompt --contract contract.json --lang en
```

With a Pydantic model: `mini from-schema -p tk --pydantic app.models:Ticket --out contract.json`. In your application, the instruction comes from the contract and the answer is validated and repaired before the JSON is delivered:

```python
from minifmt import Contract, spec_block, parse
from minifmt.ai import repair_request, merge_repair

contract = Contract.load("contract.json")
system = spec_block(contract, "en")                   # system message of your AI call
text = call_your_ai(system, task)                     # your provider, unchanged
doc = parse(text, contract, strict=False)             # valid records + errors with their line
if doc.errors:
    request = repair_request(text, contract, "en")    # only the invalid lines
    fixed = merge_repair(text, call_your_ai(request.system, request.user), contract, request)
    doc = fixed.document
tickets = doc.to_canonical()["records"]               # the JSON your application expects
```

## What about savings?

**Tokens** are pieces of text counted for API billing. At the same model and rate, fewer response tokens mean lower output cost. Total cost also includes instructions and corrections.

The same 20-ticket output takes 443 JSON tokens, 304 TOON tokens, and **182 `.mini` (`compact-rows`) tokens (−58.9%)** with `o200k_base`. The lean `.mini` prompt is just **70 tokens**; retries are extra. At real scale (`12,500` USGS events), `.mini` (`domain/2`) averages `115.6` tokens/event vs `252.1` compact JSON and `170.7` CSV + schema. [Explore scale validation](/validacion/) and [Timeline](/historia/).

<details><summary>Already familiar with .mini: commands and references</summary>

`mini build sample.json --prefix ticket --out .mini --lang en` creates the same toolkit without the wizard. Multiple sample files are accepted. For JSON Schema, see `mini from-schema --help` and the [`domain/2` & `compact-rows` profile](/docs/profile/).

The [14 historical sample families (SPEC 1.1)](/docs/forks/) are optional. The [playground](/playground/) teaches the current `compact-rows` syntax. Generated toolkits use Python; [Node/TypeScript](/docs/typescript/) and the [format timeline](/historia/) document the transition from SPEC 1.1 to `domain/2`.

</details>
