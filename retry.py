"""Second, statement-level prompts for the three unsuccessful expression edits."""
from pathlib import Path
import sys
import model_edits as gen

gen.SYSTEM = ("You are a Python programmer. Write one complete assignment statement "
              "in plain Python, without explanations or markdown.")
gen.TASKS = {
    'click_init': """Write a single Python assignment updating self.show_default.
Use a ternary expression to assign True to self.show_default if the local variable
show_default is None and otherwise assign the original show_default value.
Examples: None -> True, False -> False, True -> True. No code fences.""",
    'slug_init': """Define a Python string constant named CLI_SEPARATOR.
Its value is a single underscore character. Write the assignment statement.""",
    'click_repair': """Write the Python assignment to default_string with a ternary conditional expression.
If self.show_default is None, assign str(default_value) to default_string.
Otherwise assign an empty string. Write only the assignment."""
}
if __name__ == '__main__':
    dest = Path(sys.argv[2])
    if dest.exists():
        raise SystemExit("Choose a new output path.")
    gen.generate(Path(sys.argv[1]), dest, one_line="--multiline" not in sys.argv)
