"""Generate narrowly scoped edits offline. Review the JSON before using any code."""
import argparse
import hashlib
import json
from pathlib import Path

MODEL = "Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF"
FILENAME = "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"
DIGEST = "cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046"
SYSTEM = ("You edit Python 3. Fill the single <HOLE> in the given code. Return ONLY "
          "the missing Python expression on one line. No markdown, no assignment, "
          "no return keyword, no comments.")
TASKS = {
    "click_init": """In my CLI help, I want to see defaults including False for ordinary flags.
The inherited setting has already been resolved. If show_default is None, use True.
Keep explicit values including False unchanged. Fill the right hand side.
    if show_default is None and parent is not None:
        show_default = parent.show_default
    self.show_default: t.Optional[bool] = <HOLE>""",
    "slug_init": """My personal command line tool should join words with an underscore by default.
Give the Python string literal for an underscore. The same constant is used in the CLI help.
    CLI_SEPARATOR = <HOLE>
    parser.add_argument("--separator", type=str, default=CLI_SEPARATOR,
                        help="Separator between words. By default " + CLI_SEPARATOR)""",
    "tqdm_init": """In my progress display always show hours, minutes and seconds, even for short jobs.
Use one f-string with zero padding to two digits per field HH:MM:SS.
Replace both branches of:
    if h:
        return '{0:d}:{1:02d}:{2:02d}'.format(h, m, s)
    else:
        return '{0:02d}:{1:02d}'.format(m, s)
New code:
    mins, s = divmod(int(t), 60)
    h, m = divmod(mins, 60)
    return <HOLE>""",
    "click_repair": """After an update, my CLI --help no longer displays a False default for --dry-run.
Keep the upstream behavior for explicit option policy. In the indicated branch use the
string representation of default_value when self.show_default is None, otherwise the empty string.
This branch is only reached when the effective show_default is true.
    elif self.is_bool_flag and not self.secondary_opts and not default_value:
        default_string = <HOLE>
    else:
        default_string = str(default_value)""",
    "tqdm_repair": """Resolve a merge conflict in the progress display. My local preference is to
always show hours, minutes and seconds, even for short jobs. Use an f-string
with zero padding to two digits per field HH:MM:SS. New upstream uses
    return f'{h:d}:{m:02d}:{s:02d}' if h else f'{m:02d}:{s:02d}'
Desired code:
    mins, s = divmod(int(t), 60)
    h, m = divmod(mins, 60)
    return <HOLE>""",
}


def generate(model_path, output, one_line=True):
    import llama_cpp
    with model_path.open('rb') as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == DIGEST
    model = llama_cpp.Llama(model_path=str(model_path), n_ctx=1024,
                             n_threads=4, n_threads_batch=4,
                             n_gpu_layers=0, seed=42, verbose=False)
    log = {"model": MODEL, "file": FILENAME, "sha256": DIGEST,
           "llama-cpp-python": llama_cpp.__version__, "system": SYSTEM,
           "temperature": 0.0, "seed": 42, "edits": {}}
    for key, task in TASKS.items():
        prompt = (f"<|im_start|>system\n{SYSTEM}<|im_end|>\n"
                  f"<|im_start|>user\n{task}<|im_end|>\n<|im_start|>assistant\n")
        result = model(prompt, temperature=0.0, max_tokens=80,
                       stop=["<|im_end|>", "<|endoftext|>"] + (["\n"] if one_line else []), seed=42)
        raw = result["choices"][0]["text"]
        log["edits"][key] = dict(prompt=task, raw=raw, usage=result["usage"])
        print(key, repr(raw), flush=True)
        output.write_text(json.dumps(log, ensure_ascii=False, indent=2) + '\n')
    model.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    if args.output.exists():
        p.error("Choose a new output path to preserve earlier generations.")
    generate(args.model, args.output)
