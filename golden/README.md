# Golden files

Each `*.json` file is one run of the original `sampling-plan-calculator` command line
(`cli.js`) on synthetic inputs. A file holds `argv`, the exit code, `stdout`, and `stderr`.
Case names start with `clean-` (valid input), `defect-` (planted bad input, exit 2), or
`edge-` (boundary input, including the exit 1 "no plan" case).

`demo.txt` is the output of the demo of the original, without the last line that reports
the SVG file (the port does not write SVG).

The tests compare `stdout` and the exit code exactly. They compare `stderr` exactly, except for
the usage line, which names the program and is different by design.
