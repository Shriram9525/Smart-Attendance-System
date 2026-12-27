import re
import subprocess
import pypdf

with open("paper.tex") as f:
    text = f.read()

# Define table fixes
def convert_to_resizebox(t_text, col_spec):
    # replace \begin{tabularx}{\columnwidth}{...} with \resizebox{\columnwidth}{!}{%\n\begin{tabular}{...}
    # and \end{tabularx} with \end{tabular}%\n}
    res = re.sub(r"\\begin\{tabularx\}\{\\columnwidth\}\{[^}]+\}", 
                 r"\\footnotesize\n\\setlength{\\tabcolsep}{3pt}\n\\resizebox{\\columnwidth}{!}{%\n\\begin{tabular}{" + col_spec + r"}", 
                 t_text)
    res = res.replace(r"\end{tabularx}", r"\end{tabular}%" + "\n}")
    return res

# 1. tab:comparison (lcccc)
pos = text.find("tab:comparison")
start = text.rfind(r"\begin{table}", 0, pos)
end = text.find(r"\end{table}", pos) + len(r"\end{table}")
t2 = text[start:end]
t2_fixed = convert_to_resizebox(t2, "lcccc")
text = text[:start] + t2_fixed + text[end:]

# 2. tab:cadence (lll)
pos = text.find("tab:cadence")
start = text.rfind(r"\begin{table}", 0, pos)
end = text.find(r"\end{table}", pos) + len(r"\end{table}")
t3 = text[start:end]
t3_fixed = convert_to_resizebox(t3, "lll")
text = text[:start] + t3_fixed + text[end:]

# 3. tab:models (llll)
pos = text.find("tab:models")
start = text.rfind(r"\begin{table}", 0, pos)
end = text.find(r"\end{table}", pos) + len(r"\end{table}")
t5 = text[start:end]
t5_fixed = convert_to_resizebox(t5, "llll")
text = text[:start] + t5_fixed + text[end:]

# 4. tab:deliv_params (ll)
pos = text.find("tab:deliv_params")
start = text.rfind(r"\begin{table}", 0, pos)
end = text.find(r"\end{table}", pos) + len(r"\end{table}")
t7 = text[start:end]
t7_fixed = convert_to_resizebox(t7, "ll")
text = text[:start] + t7_fixed + text[end:]

# 5. tab:emp_id (lcccc)
pos = text.find("tab:emp_id")
start = text.rfind(r"\begin{table}", 0, pos)
end = text.find(r"\end{table}", pos) + len(r"\end{table}")
t8 = text[start:end]
t8_fixed = convert_to_resizebox(t8, "lcccc")
text = text[:start] + t8_fixed + text[end:]

# 6. tab:emp_cues (lccc)
pos = text.find("tab:emp_cues")
start = text.rfind(r"\begin{table}", 0, pos)
end = text.find(r"\end{table}", pos) + len(r"\end{table}")
t9 = text[start:end]
t9_fixed = convert_to_resizebox(t9, "lccc")
text = text[:start] + t9_fixed + text[end:]

# 7. tab:emp_latency (cccc)
pos = text.find("tab:emp_latency")
start = text.rfind(r"\begin{table}", 0, pos)
end = text.find(r"\end{table}", pos) + len(r"\end{table}")
t10 = text[start:end]
t10_fixed = convert_to_resizebox(t10, "cccc")
text = text[:start] + t10_fixed + text[end:]

with open("paper.tex", "w") as f:
    f.write(text)

print("Updated paper.tex tables successfully!")
