# Figure and table scripts

Regenerate the thesis figures (`fig/*.pdf`) and table bodies from the raw results in
`cloudlab/results/latency_throughput.csv`. Run from the repository root:

```bash
python3 TCC/scripts/make_figs.py . TCC/fig /tmp/preview          # data figures
python3 TCC/scripts/make_diagrams.py TCC/fig /tmp/preview         # architecture and message-flow diagrams
python3 TCC/scripts/make_tables.py . /tmp/tables                  # LaTeX table rows (pt-BR number format)
```

Microbenchmark values (M1-M4) are embedded in `make_figs.py`; `style.py` holds the shared palette and formatting.
