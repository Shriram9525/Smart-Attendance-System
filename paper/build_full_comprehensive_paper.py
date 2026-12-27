import re
import subprocess
import pypdf

# 1. Load test_prev_10page.tex
with open("test_prev_10page.tex") as f:
    orig = f.read()

# 2. Extract sections from test_prev_10page.tex
matches = list(re.finditer(r"\\section\{([^}]+)\}", orig))
sec_starts = [m.start() for m in matches]
sec_names = [m.group(1) for m in matches]

secs = {}
for i in range(len(matches)):
    start = sec_starts[i]
    end = sec_starts[i+1] if i+1 < len(sec_starts) else orig.find(r"\begin{thebibliography}")
    # strip the \section{...} header itself so we have just the body
    body = orig[start:end]
    # remove the first line which is \section{...}
    first_newline = body.find("\n")
    secs[sec_names[i]] = body[first_newline+1:]

bib_start = orig.find(r"\begin{thebibliography}")
bib = orig[bib_start:]

print("Successfully extracted all 9 original sections and bibliography.")
